import re
from datetime import datetime
from html import escape
from urllib.parse import parse_qs, urlparse

from aiogram.enums import ButtonStyle, MessageEntityType
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, Message

from config import settings
from moderation import GROUP_CHAT_TYPES
import db

def as_code(value: int) -> str:
    return f"<code>{value}</code>"

def safe_text(value: str | None) -> str:
    return escape(value) if value else "не указана"

def format_log_dt(ts: int) -> str:
    return datetime.fromtimestamp(ts).strftime("%d.%m.%Y %H:%M:%S")

def actor_id_or_zero(message: Message) -> int:
    return message.from_user.id if message.from_user else 0

def normalize_mention(token: str) -> str:
    value = token.strip()
    if not value.startswith("@"):
        return value
    username = value[1:].rstrip(".,:;!?)]}>\"'")
    return f"@{username.lower()}" if username else value

def start_keyboard(bot_username: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="➕ Добавить в чат",
                    url=f"https://t.me/{bot_username}?startgroup=true",
                    style=ButtonStyle.SUCCESS,
                )
            ]
        ]
    )

def format_duration_ru(seconds: int) -> str:
    if seconds < 60:
        return f"{seconds} сек"
    minutes = seconds // 60
    if minutes < 60:
        return f"{minutes} мин"
    hours = minutes // 60
    if hours < 24:
        remaining_minutes = minutes % 60
        return f"{hours} ч {remaining_minutes} мин" if remaining_minutes else f"{hours} ч"
    days = hours // 24
    remaining_hours = hours % 24
    return f"{days} д {remaining_hours} ч" if remaining_hours else f"{days} д"

def now_ts() -> int:
    return int(datetime.now().timestamp())

def parse_duration_to_seconds(duration_str: str) -> int:
    duration_str = duration_str.lower().strip()
    if duration_str.isdigit():
        return int(duration_str) * 60
    units = {
        "с": 1,
        "сек": 1,
        "м": 60,
        "мин": 60,
        "ч": 3600,
        "h": 3600,
        "д": 86400,
        "d": 86400,
    }
    for suffix, multiplier in units.items():
        if duration_str.endswith(suffix):
            num = duration_str[:-len(suffix)].strip()
            if num.isdigit():
                return int(num) * multiplier
    raise ValueError(f"неверный формат времени: {duration_str}")

async def user_name(bot, chat_id: int, user_id: int) -> str:
    custom_nick = await db.get_nick(settings.db_path, chat_id, user_id)
    if custom_nick:
        return custom_nick
    try:
        member = await bot.get_chat_member(chat_id, user_id)
        full_name = member.user.full_name.strip()
        if full_name:
            return full_name
    except Exception:
        pass
    username = await db.get_username_by_user_id(settings.db_path, chat_id, user_id)
    if username:
        return f"@{username}"
    return f"id:{user_id}"

async def cache_user(chat_id: int, user) -> None:
    user_id = getattr(user, "id", None)
    if not user_id:
        return
    await db.upsert_user_profile(
        settings.db_path,
        chat_id=chat_id,
        user_id=int(user_id),
        username=getattr(user, "username", None),
        updated_at=now_ts(),
    )


def _message_entities(message: Message) -> list:
    entities: list = []
    if message.entities:
        entities.extend(message.entities)
    if message.caption_entities:
        entities.extend(message.caption_entities)
    return entities


def _entity_text(message: Message, entity) -> str:
    text = message.text or message.caption or ""
    if hasattr(entity, "extract_from"):
        return entity.extract_from(text)
    return text[entity.offset : entity.offset + entity.length]


def _collect_mentions(message: Message, args: str) -> list[str]:
    source_text = (message.text or message.caption or "").strip()
    args_text = args.strip() if args else ""
    if not args_text and " " in source_text:
        args_text = source_text.split(maxsplit=1)[1].strip()

    found: list[str] = []
    seen: set[str] = set()

    def add(raw: str) -> None:
        token = normalize_mention(raw.strip())
        if not token.startswith("@") or len(token) < 2:
            return
        if token in seen:
            return
        seen.add(token)
        found.append(token)

    if source_text:
        for entity in _message_entities(message):
            if entity.type == MessageEntityType.MENTION:
                add(_entity_text(message, entity))

    for part in args_text.split():
        if part.startswith("@"):
            add(part)

    for raw in re.findall(r"@[A-Za-z0-9_]{4,32}", source_text):
        add(raw)
    for raw in re.findall(r"@[A-Za-z0-9_]{4,32}", args_text):
        add(raw)

    return found


async def _warm_chat_usernames(bot, chat_id: int) -> None:
    if chat_id >= 0:
        return
    try:
        members = await bot.get_chat_administrators(chat_id)
    except Exception:
        return
    ts = now_ts()
    for member in members:
        user = member.user
        await db.upsert_user_profile(
            settings.db_path,
            chat_id=chat_id,
            user_id=user.id,
            username=user.username,
            updated_at=ts,
        )


async def _refresh_member(bot, chat_id: int, user_id: int) -> None:
    try:
        member = await bot.get_chat_member(chat_id, user_id)
    except Exception:
        return
    await cache_user(chat_id, member.user)


async def _resolve_username(bot, chat_id: int, mention: str) -> int | None:
    token = normalize_mention(mention)
    username = token.lstrip("@")
    if not username:
        return None

    cached = await db.get_user_id_by_username(settings.db_path, chat_id, token)
    if cached is not None:
        if chat_id < 0:
            await _refresh_member(bot, chat_id, cached)
        return cached

    cached_global = await db.get_user_id_by_username_global(settings.db_path, token)
    if cached_global is not None:
        await db.upsert_user_profile(
            settings.db_path,
            chat_id=chat_id,
            user_id=cached_global,
            username=username,
            updated_at=now_ts(),
        )
        if chat_id < 0:
            await _refresh_member(bot, chat_id, cached_global)
        return cached_global

    for query in (f"@{username}", username):
        try:
            tg_chat = await bot.get_chat(query)
            user_id = int(tg_chat.id)
            if user_id <= 0:
                continue
            await cache_user(chat_id, tg_chat)
            return user_id
        except Exception:
            continue

    return None


async def remember_user_from_message(message: Message) -> None:
    if message.chat.type not in GROUP_CHAT_TYPES:
        return
    if message.from_user:
        await cache_user(message.chat.id, message.from_user)
    for entity in _message_entities(message):
        if entity.type == MessageEntityType.TEXT_MENTION and entity.user:
            await cache_user(message.chat.id, entity.user)


async def resolve_target_user_id(message: Message, bot, args: str) -> tuple[int | None, bool]:
    if message.reply_to_message and message.reply_to_message.from_user:
        user = message.reply_to_message.from_user
        await cache_user(message.chat.id, user)
        return user.id, True

    source_text = message.text or message.caption or ""
    if source_text:
        for entity in _message_entities(message):
            if entity.type == MessageEntityType.TEXT_MENTION and entity.user:
                await cache_user(message.chat.id, entity.user)
                return entity.user.id, False
            if entity.type == MessageEntityType.TEXT_LINK and entity.url:
                parsed = urlparse(entity.url)
                if parsed.scheme == "tg" and parsed.netloc == "user":
                    user_id_raw = parse_qs(parsed.query).get("id", [None])[0]
                    if user_id_raw and str(user_id_raw).isdigit():
                        user_id = int(user_id_raw)
                        if message.chat.type in GROUP_CHAT_TYPES:
                            await _refresh_member(bot, message.chat.id, user_id)
                        return user_id, False

    mentions = _collect_mentions(message, args)
    warmed = False
    for token in mentions:
        user_id = await _resolve_username(bot, message.chat.id, token)
        if user_id is not None:
            return user_id, False
        if not warmed and message.chat.type in GROUP_CHAT_TYPES:
            await _warm_chat_usernames(bot, message.chat.id)
            warmed = True
            user_id = await _resolve_username(bot, message.chat.id, token)
            if user_id is not None:
                return user_id, False

    args_text = (args or "").strip()
    if not args_text and " " in source_text.strip():
        args_text = source_text.strip().split(maxsplit=1)[1].strip()
    for part in args_text.split():
        if part.isdigit() and len(part) >= 5:
            return int(part), False

    return None, False