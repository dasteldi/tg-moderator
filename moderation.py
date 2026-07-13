from __future__ import annotations

from aiogram import Bot
from aiogram.enums import ChatMemberStatus
from aiogram.types import ChatPermissions, Message

import db

GROUP_CHAT_TYPES = {"group", "supergroup"}


def is_group_message(message: Message) -> bool:
    return message.chat.type in GROUP_CHAT_TYPES


async def is_admin(bot: Bot, chat_id: int, user_id: int) -> bool:
    member = await bot.get_chat_member(chat_id, user_id)
    return member.status in {ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.CREATOR}


async def get_user_level(bot: Bot, db_path: str, chat_id: int, user_id: int) -> int:
    member = await bot.get_chat_member(chat_id, user_id)
    if member.status == ChatMemberStatus.CREATOR:
        return 4

    stored_level = await db.get_access_level(db_path, chat_id, user_id)
    if stored_level is None:
        return 0
    return stored_level


async def ensure_level_action(
    message: Message,
    bot: Bot,
    db_path: str,
    min_level: int,
    command_name: str,
) -> bool:
    if not message.from_user:
        return False
    if not is_group_message(message):
        await message.answer("Команда доступна только в группе.")
        return False
    actor_level = await get_user_level(bot, db_path, message.chat.id, message.from_user.id)
    if actor_level < min_level:
        await message.answer(
            f"Недостаточно прав для /{command_name}. "
            f"Нужен уровень {min_level}, ваш уровень: {actor_level}."
        )
        return False
    return True


async def ensure_bot_permission(message: Message, bot: Bot, *, reason: str) -> bool:
    me = await bot.get_me()
    bot_member = await bot.get_chat_member(message.chat.id, me.id)
    if bot_member.status not in {ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.CREATOR}:
        await message.answer("Бот должен быть администратором группы.")
        return False

    if not getattr(bot_member, "can_restrict_members", False):
        await message.answer(reason)
        return False
    return True


async def ensure_bot_can_restrict(message: Message, bot: Bot) -> bool:
    return await ensure_bot_permission(
        message,
        bot,
        reason="У бота нет права 'Блокировать пользователей' (restrict members).",
    )


async def ensure_bot_can_ban(message: Message, bot: Bot) -> bool:
    return await ensure_bot_permission(
        message,
        bot,
        reason="У бота нет права 'Блокировать пользователей' (ban/restrict).",
    )


def parse_target_token(message: Message, args: str) -> tuple[str | None, bool]:
    if message.reply_to_message and message.reply_to_message.from_user:
        return None, True

    parts = args.split()
    if not parts:
        return None, False
    return parts[0], False


def extract_reason_from_tokens(
    args: str,
    reply_used: bool,
    skip_tokens_without_reply: int = 1,
    skip_tokens_with_reply: int = 0,
) -> str | None:
    parts = args.split()
    if not parts:
        return None
    skip_count = skip_tokens_with_reply if reply_used else skip_tokens_without_reply
    if len(parts) <= skip_count:
        return None
    return " ".join(parts[skip_count:]).strip() or None


def mute_permissions() -> ChatPermissions:
    return ChatPermissions(
        can_send_messages=False,
        can_send_audios=False,
        can_send_documents=False,
        can_send_photos=False,
        can_send_videos=False,
        can_send_video_notes=False,
        can_send_voice_notes=False,
        can_send_polls=False,
        can_send_other_messages=False,
        can_add_web_page_previews=False,
        can_change_info=False,
        can_invite_users=False,
        can_pin_messages=False,
        can_manage_topics=False,
    )


def unmute_permissions() -> ChatPermissions:
    return ChatPermissions(
        can_send_messages=True,
        can_send_audios=True,
        can_send_documents=True,
        can_send_photos=True,
        can_send_videos=True,
        can_send_video_notes=True,
        can_send_voice_notes=True,
        can_send_polls=True,
        can_send_other_messages=True,
        can_add_web_page_previews=True,
        can_change_info=False,
        can_invite_users=True,
        can_pin_messages=False,
        can_manage_topics=False,
    )
