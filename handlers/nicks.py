from __future__ import annotations

from aiogram import Bot, Dispatcher
from aiogram.filters import Command, CommandObject
from aiogram.types import Message

from config import settings
from moderation import ensure_level_action
import db
from utils import as_code, now_ts, resolve_target_user_id, safe_text, display_name_for_user_with_bot

def setup(dp: Dispatcher) -> None:
    @dp.message(Command("snick"))
    async def cmd_snick(message: Message, bot: Bot, command: CommandObject) -> None:
        if not await ensure_level_action(message, bot, settings.db_path, min_level=1, command_name="snick"):
            return
        args = (command.args or "").strip()
        parts = args.split()
        target_id, used_reply = await resolve_target_user_id(message, bot, args)
        if target_id is None:
            await message.answer("ℹ️ <b>Использование:</b> <code>/snick [цель] [ник]</code>", parse_mode="HTML")
            return
        nick_start = 0 if used_reply else 1
        if len(parts) <= nick_start:
            await message.answer("⚠️ Укажите ник. Пример: <code>/snick @user King</code>", parse_mode="HTML")
            return
        nick = " ".join(parts[nick_start:]).strip()
        if len(nick) > 32:
            await message.answer("⚠️ Ник слишком длинный. Максимум 32 символа.", parse_mode="HTML")
            return
        await db.set_nick(
            settings.db_path,
            chat_id=message.chat.id,
            user_id=target_id,
            nick=nick,
            updated_by=message.from_user.id if message.from_user else 0,
            updated_at=now_ts(),
        )
        await db.add_action_log(
            settings.db_path,
            chat_id=message.chat.id,
            actor_id=message.from_user.id if message.from_user else 0,
            target_id=target_id,
            action="snick",
            details=nick,
            created_at=now_ts(),
        )
        await message.answer(
            f"✅ <b>Ник установлен</b>\n"
            f"👤 Пользователь: {as_code(target_id)}\n"
            f"🏷 Ник: <b>{safe_text(nick)}</b>",
            parse_mode="HTML",
        )

    @dp.message(Command("rnick"))
    async def cmd_rnick(message: Message, bot: Bot, command: CommandObject) -> None:
        if not await ensure_level_action(message, bot, settings.db_path, min_level=1, command_name="rnick"):
            return
        args = (command.args or "").strip()
        target_id, _ = await resolve_target_user_id(message, bot, args)
        if target_id is None:
            await message.answer("ℹ️ <b>Использование:</b> <code>/rnick [цель]</code>", parse_mode="HTML")
            return
        await db.remove_nick(settings.db_path, message.chat.id, target_id)
        await db.add_action_log(
            settings.db_path,
            chat_id=message.chat.id,
            actor_id=message.from_user.id if message.from_user else 0,
            target_id=target_id,
            action="rnick",
            details=None,
            created_at=now_ts(),
        )
        await message.answer(f"✅ Ник для пользователя {as_code(target_id)} удален.", parse_mode="HTML")

    @dp.message(Command("gnick"))
    async def cmd_gnick(message: Message, bot: Bot, command: CommandObject) -> None:
        if not await ensure_level_action(message, bot, settings.db_path, min_level=1, command_name="gnick"):
            return
        args = (command.args or "").strip()
        target_id, _ = await resolve_target_user_id(message, bot, args)
        if target_id is None:
            await message.answer("ℹ️ <b>Использование:</b> <code>/gnick [цель]</code>", parse_mode="HTML")
            return
        nick = await db.get_nick(settings.db_path, message.chat.id, target_id)
        if nick:
            await message.answer(
                f"🏷 <b>Ник пользователя</b>\n"
                f"👤 {as_code(target_id)}\n"
                f"Ник: <b>{safe_text(nick)}</b>",
                parse_mode="HTML",
            )
            return
        username = await db.get_username_by_user_id(settings.db_path, message.chat.id, target_id)
        fallback = f"@{username}" if username else "не найден"
        await message.answer(
            f"🏷 <b>Кастомный ник не установлен</b>\n"
            f"👤 {as_code(target_id)}\n"
            f"Telegram username: <b>{safe_text(fallback)}</b>",
            parse_mode="HTML",
        )

    @dp.message(Command("nlist"))
    async def cmd_nlist(message: Message, bot: Bot) -> None:
        if not await ensure_level_action(message, bot, settings.db_path, min_level=1, command_name="nlist"):
            return
        rows = await db.list_nicks(settings.db_path, message.chat.id, limit=100)
        if not rows:
            await message.answer("📭 Список ников пуст.", parse_mode="HTML")
            return
        lines = ["🏷 <b>Список ников</b> (до 100):", ""]
        for index, (user_id, nick) in enumerate(rows, start=1):
            lines.append(f"{index}. <b>{safe_text(nick)}</b> — {as_code(user_id)}")
        await message.answer("\n".join(lines), parse_mode="HTML")