from __future__ import annotations

from aiogram import Bot, Dispatcher
from aiogram.enums import ChatMemberStatus
from aiogram.filters import Command, CommandObject
from aiogram.types import Message

from config import settings
from moderation import get_user_level
import db
from utils import as_code, now_ts, resolve_target_user_id, actor_id_or_zero

def setup(dp: Dispatcher) -> None:
    @dp.message(Command("mylevel"))
    async def cmd_mylevel(message: Message, bot: Bot) -> None:
        if not message.from_user:
            return
        if message.chat.type not in ("group", "supergroup"):
            await message.answer("ℹ️ Команда доступна только в группе.")
            return
        level = await get_user_level(bot, settings.db_path, message.chat.id, message.from_user.id)
        await message.answer(f"🛡 <b>Ваш уровень доступа:</b> <b>{level}</b>", parse_mode="HTML")

    @dp.message(Command("setlevel"))
    async def cmd_setlevel(message: Message, bot: Bot, command: CommandObject) -> None:
        if not message.from_user:
            return
        if message.chat.type not in ("group", "supergroup"):
            await message.answer("ℹ️ Команда доступна только в группе.")
            return
        actor_level = await get_user_level(bot, settings.db_path, message.chat.id, message.from_user.id)
        if actor_level != 4:
            await message.answer("⛔ Только владелец чата (уровень 4) может выдавать уровни.")
            return
        args = (command.args or "").strip()
        parts = args.split()
        target_id, used_reply = await resolve_target_user_id(message, bot, args)
        if target_id is None:
            await message.answer(
                "ℹ️ <b>Использование:</b>\n<code>/setlevel [цель] &lt;0|1|2|3&gt;</code>",
                parse_mode="HTML",
            )
            return
        level_token_index = 0 if used_reply else 1
        if len(parts) <= level_token_index:
            await message.answer(
                "ℹ️ <b>Использование:</b>\n<code>/setlevel [цель] &lt;0|1|2|3&gt;</code>",
                parse_mode="HTML",
            )
            return
        if not parts[level_token_index].isdigit():
            await message.answer("⚠️ Уровень должен быть числом: 0, 1, 2 или 3.")
            return
        new_level = int(parts[level_token_index])
        if new_level not in {0, 1, 2, 3}:
            await message.answer("⚠️ Доступные уровни: 0, 1, 2, 3.")
            return
        target_member = await bot.get_chat_member(message.chat.id, target_id)
        if target_member.status == ChatMemberStatus.CREATOR:
            await message.answer("ℹ️ Владелец всегда имеет уровень 4.")
            return
        if target_member.status == ChatMemberStatus.ADMINISTRATOR:
            await message.answer("⛔ Нельзя назначать уровни администраторам Telegram.")
            return
        if new_level == 0:
            await db.remove_access_level(settings.db_path, message.chat.id, target_id)
            await db.add_action_log(
                settings.db_path,
                chat_id=message.chat.id,
                actor_id=actor_id_or_zero(message),
                target_id=target_id,
                action="setlevel",
                details="level=0",
                created_at=now_ts(),
            )
            await message.answer(
                f"✅ <b>Уровень доступа сброшен</b>\n"
                f"👤 ID: {as_code(target_id)}\n"
                "Новый уровень: <b>0</b>",
                parse_mode="HTML",
            )
            return
        await db.set_access_level(
            settings.db_path,
            chat_id=message.chat.id,
            user_id=target_id,
            level=new_level,
            assigned_by=message.from_user.id,
            assigned_at=now_ts(),
        )
        await db.add_action_log(
            settings.db_path,
            chat_id=message.chat.id,
            actor_id=actor_id_or_zero(message),
            target_id=target_id,
            action="setlevel",
            details=f"level={new_level}",
            created_at=now_ts(),
        )
        await message.answer(
            f"✅ <b>Уровень доступа обновлен</b>\n"
            f"👤 ID: {as_code(target_id)}\n"
            f"Новый уровень: <b>{new_level}</b>",
            parse_mode="HTML",
        )