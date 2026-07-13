from __future__ import annotations

import re
from datetime import datetime
from html import escape
from urllib.parse import parse_qs, urlparse

from aiogram.enums import MessageEntityType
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
                    text="➕ Добавить бота в чат",
                    url=f"https://t.me/{bot_username}?startgroup=true",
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
    raise ValueError(f"Invalid duration format: {duration_str}")

async def display_name_for_user(chat_id: int, user_id: int) -> str:
    custom_nick = await db.get_nick(settings.db_path, chat_id, user_id)
    if custom_nick:
        return custom_nick
    return f"id:{user_id}"

async def display_name_for_user_with_bot(bot, chat_id: int, user_id: int) -> str:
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

async def remember_user_from_message(message: Message) -> None:
    if message.chat.type not in GROUP_CHAT_TYPES:
        return
    if not message.from_user:
        return
    await db.upsert_user_profile(
        settings.db_path,
        chat_id=message.chat.id,
        user_id=message.from_user.id,
        username=message.from_user.username,
        updated_at=now_ts(),
    )

async def resolve_target_user_id(message: Message, bot, args: str) -> tuple[int | None, bool]:
    if message.reply_to_message and message.reply_to_message.from_user:
        return message.reply_to_message.from_user.id, True

    source_text = (message.text or "").strip()
    args_text = args.strip() if args else source_text.split(maxsplit=1)[1].strip() if " " in source_text else ""

    if message.entities and message.text:
        for entity in message.entities:
            if entity.type == MessageEntityType.TEXT_MENTION and entity.user:
                await db.upsert_user_profile(
                    settings.db_path,
                    chat_id=message.chat.id,
                    user_id=entity.user.id,
                    username=entity.user.username,
                    updated_at=now_ts(),
                )
                return entity.user.id, False
            if entity.type == MessageEntityType.TEXT_LINK and entity.url:
                parsed = urlparse(entity.url)
                if parsed.scheme == "tg" and parsed.netloc == "user":
                    user_id_raw = parse_qs(parsed.query).get("id", [None])[0]
                    if user_id_raw and str(user_id_raw).isdigit():
                        return int(user_id_raw), False

    parts = args_text.split()
    if not parts:
        return None, False

    mention_candidates: list[str] = []
    if message.entities and message.text:
        for entity in message.entities:
            if entity.type == MessageEntityType.MENTION:
                raw_value = message.text[entity.offset : entity.offset + entity.length]
                value = normalize_mention(raw_value.strip())
                if value.startswith("@"):
                    mention_candidates.append(value)

    mention_candidates.extend(normalize_mention(part) for part in parts if part.startswith("@"))
    mention_candidates.extend(normalize_mention(m) for m in re.findall(r"@[A-Za-z0-9_]{3,}", source_text))
    mention_candidates.extend(normalize_mention(m) for m in re.findall(r"@[A-Za-z0-9_]{3,}", args_text))

    id_candidates = [part for part in parts if part.isdigit() and len(part) >= 5]

    for token in mention_candidates:
        user_id = await db.get_user_id_by_username(settings.db_path, message.chat.id, token)
        if user_id is not None:
            return user_id, False
        try:
            user_chat = await bot.get_chat(token)
            if user_chat.id:
                resolved_user_id = int(user_chat.id)
                await db.upsert_user_profile(
                    settings.db_path,
                    chat_id=message.chat.id,
                    user_id=resolved_user_id,
                    username=token.lstrip("@"),
                    updated_at=now_ts(),
                )
                return resolved_user_id, False
        except Exception:
            continue

    if id_candidates:
        return int(id_candidates[0]), False

    return None, False