from __future__ import annotations

from datetime import datetime, timedelta, timezone

from aiogram import Bot, Dispatcher, F, types
from aiogram.enums import ChatMemberStatus
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command, CommandObject
from aiogram.types import Message

from config import settings
from moderation import (
    GROUP_CHAT_TYPES,
    ensure_bot_can_ban,
    ensure_bot_can_restrict,
    ensure_level_action,
    extract_reason_from_tokens,
    is_admin,
    mute_permissions,
    unmute_permissions,
)
import db
from utils import (
    actor_id_or_zero,
    as_code,
    display_name_for_user_with_bot,
    format_log_dt,
    now_ts,
    parse_duration_to_seconds,
    resolve_target_user_id,
    safe_text,
    format_duration_ru,
)

def setup(dp: Dispatcher) -> None:
    @dp.message(Command("ban"))
    async def cmd_ban(message: Message, bot: Bot, command: CommandObject) -> None:
        if not await ensure_level_action(message, bot, settings.db_path, min_level=3, command_name="ban"):
            return
        if not await ensure_bot_can_ban(message, bot):
            return
        args = (command.args or "").strip()
        target_id, used_reply = await resolve_target_user_id(message, bot, args)
        if target_id is None:
            await message.answer("⚠️ Не удалось определить пользователя.", parse_mode="HTML")
            return
        if await is_admin(bot, message.chat.id, target_id):
            await message.answer("⛔ Нельзя банить администратора.")
            return
        reason = extract_reason_from_tokens(args, reply_used=used_reply, skip_tokens_without_reply=1, skip_tokens_with_reply=0)
        try:
            await bot.ban_chat_member(chat_id=message.chat.id, user_id=target_id)
        except TelegramBadRequest as exc:
            await message.answer(f"❌ <b>Не удалось забанить:</b> {safe_text(exc.message)}", parse_mode="HTML")
            return
        await db.add_action_log(
            settings.db_path,
            chat_id=message.chat.id,
            actor_id=actor_id_or_zero(message),
            target_id=target_id,
            action="ban",
            details=reason,
            created_at=now_ts(),
        )
        target_name = await display_name_for_user_with_bot(bot, message.chat.id, target_id)
        await message.answer(
            f"🔨 <b>Пользователь забанен</b>\n"
            f"👤 Пользователь: <b>{safe_text(target_name)}</b> ({as_code(target_id)})\n"
            f"📝 Причина: <i>{safe_text(reason)}</i>",
            parse_mode="HTML",
        )

    @dp.message(Command("unban"))
    async def cmd_unban(message: Message, bot: Bot, command: CommandObject) -> None:
        if not await ensure_level_action(message, bot, settings.db_path, min_level=3, command_name="unban"):
            return
        if not await ensure_bot_can_ban(message, bot):
            return
        args = (command.args or "").strip()
        target_id, _ = await resolve_target_user_id(message, bot, args)
        if target_id is None:
            await message.answer("ℹ️ <b>Использование:</b> <code>/unban [цель]</code>", parse_mode="HTML")
            return
        try:
            await bot.unban_chat_member(chat_id=message.chat.id, user_id=target_id, only_if_banned=True)
        except TelegramBadRequest as exc:
            await message.answer(f"❌ <b>Не удалось разбанить:</b> {safe_text(exc.message)}", parse_mode="HTML")
            return
        await db.add_action_log(
            settings.db_path,
            chat_id=message.chat.id,
            actor_id=actor_id_or_zero(message),
            target_id=target_id,
            action="unban",
            details=None,
            created_at=now_ts(),
        )
        target_name = await display_name_for_user_with_bot(bot, message.chat.id, target_id)
        await message.answer(
            f"✅ <b>Пользователь разбанен</b>\n"
            f"👤 Пользователь: <b>{safe_text(target_name)}</b> ({as_code(target_id)})",
            parse_mode="HTML",
        )

    @dp.message(Command("kick"))
    async def cmd_kick(message: Message, bot: Bot, command: CommandObject) -> None:
        if not await ensure_level_action(message, bot, settings.db_path, min_level=2, command_name="kick"):
            return
        if not await ensure_bot_can_ban(message, bot):
            return
        args = (command.args or "").strip()
        target_id, used_reply = await resolve_target_user_id(message, bot, args)
        if target_id is None:
            await message.answer("⚠️ Не удалось определить пользователя.", parse_mode="HTML")
            return
        if await is_admin(bot, message.chat.id, target_id):
            await message.answer("⛔ Нельзя кикать администратора.")
            return
        reason = extract_reason_from_tokens(args, reply_used=used_reply, skip_tokens_without_reply=1, skip_tokens_with_reply=0)
        try:
            await bot.ban_chat_member(chat_id=message.chat.id, user_id=target_id)
            await bot.unban_chat_member(chat_id=message.chat.id, user_id=target_id)
        except TelegramBadRequest as exc:
            await message.answer(f"❌ <b>Не удалось кикнуть:</b> {safe_text(exc.message)}", parse_mode="HTML")
            return
        await db.add_action_log(
            settings.db_path,
            chat_id=message.chat.id,
            actor_id=actor_id_or_zero(message),
            target_id=target_id,
            action="kick",
            details=reason,
            created_at=now_ts(),
        )
        target_name = await display_name_for_user_with_bot(bot, message.chat.id, target_id)
        await message.answer(
            f"👢 <b>Пользователь кикнут</b>\n"
            f"👤 Пользователь: <b>{safe_text(target_name)}</b> ({as_code(target_id)})\n"
            f"📝 Причина: <i>{safe_text(reason)}</i>",
            parse_mode="HTML",
        )

    @dp.message(Command("mute"))
    async def cmd_mute(message: Message, bot: Bot, command: CommandObject) -> None:
        if not await ensure_level_action(message, bot, settings.db_path, min_level=1, command_name="mute"):
            return
        if not await ensure_bot_can_restrict(message, bot):
            return
        args = (command.args or "").strip()
        parts = args.split()
        target_id, used_reply = await resolve_target_user_id(message, bot, args)
        if target_id is None:
            await message.answer("⚠️ Не удалось определить пользователя.", parse_mode="HTML")
            return
        if await is_admin(bot, message.chat.id, target_id):
            await message.answer("⛔ Нельзя мутить администратора.")
            return
        duration_token_index = 0 if used_reply else 1
        if len(parts) <= duration_token_index:
            await message.answer(
                "ℹ️ <b>Использование:</b>\n<code>/mute [цель] &lt;10m|2h|1d|минуты&gt; [причина]</code>",
                parse_mode="HTML",
            )
            return
        try:
            duration_seconds = parse_duration_to_seconds(parts[duration_token_index])
        except ValueError:
            await message.answer(
                "⚠️ Неверный формат времени.\nПримеры: <code>10m</code>, <code>2h</code>, <code>1d</code>, <code>30</code>",
                parse_mode="HTML",
            )
            return
        duration_human = format_duration_ru(duration_seconds)
        until_dt = datetime.now(timezone.utc) + timedelta(seconds=duration_seconds)
        until_unix = int(until_dt.timestamp())
        reason_start = duration_token_index + 1
        reason = " ".join(parts[reason_start:]).strip() or None
        try:
            await bot.restrict_chat_member(
                chat_id=message.chat.id,
                user_id=target_id,
                permissions=mute_permissions(),
                until_date=until_unix,
            )
        except TelegramBadRequest as exc:
            await message.answer(f"❌ <b>Не удалось выдать мут:</b> {safe_text(exc.message)}", parse_mode="HTML")
            return
        await db.upsert_mute(
            settings.db_path,
            chat_id=message.chat.id,
            user_id=target_id,
            until_ts=until_unix,
            reason=reason,
            created_by=message.from_user.id if message.from_user else 0,
            created_at=now_ts(),
        )
        await db.add_action_log(
            settings.db_path,
            chat_id=message.chat.id,
            actor_id=actor_id_or_zero(message),
            target_id=target_id,
            action="mute",
            details=f"{duration_human}; {reason or 'без причины'}",
            created_at=now_ts(),
        )
        target_name = await display_name_for_user_with_bot(bot, message.chat.id, target_id)
        await message.answer(
            f"🔇 <b>Пользователь замучен</b>\n"
            f"👤 Пользователь: <b>{safe_text(target_name)}</b> ({as_code(target_id)})\n"
            f"⏳ Срок: <b>{safe_text(duration_human)}</b>\n"
            f"📝 Причина: <i>{safe_text(reason)}</i>",
            parse_mode="HTML",
        )

    @dp.message(Command("unmute"))
    async def cmd_unmute(message: Message, bot: Bot, command: CommandObject) -> None:
        if not await ensure_level_action(message, bot, settings.db_path, min_level=1, command_name="unmute"):
            return
        if not await ensure_bot_can_restrict(message, bot):
            return
        args = (command.args or "").strip()
        target_id, _ = await resolve_target_user_id(message, bot, args)
        if target_id is None:
            await message.answer("⚠️ Не удалось определить пользователя.", parse_mode="HTML")
            return
        try:
            await bot.restrict_chat_member(
                chat_id=message.chat.id,
                user_id=target_id,
                permissions=unmute_permissions(),
            )
        except TelegramBadRequest as exc:
            await message.answer(f"❌ <b>Не удалось снять мут:</b> {safe_text(exc.message)}", parse_mode="HTML")
            return
        await db.delete_mute(settings.db_path, message.chat.id, target_id)
        await db.add_action_log(
            settings.db_path,
            chat_id=message.chat.id,
            actor_id=actor_id_or_zero(message),
            target_id=target_id,
            action="unmute",
            details=None,
            created_at=now_ts(),
        )
        target_name = await display_name_for_user_with_bot(bot, message.chat.id, target_id)
        await message.answer(
            f"🔊 <b>Мут снят</b>\n"
            f"👤 Пользователь: <b>{safe_text(target_name)}</b> ({as_code(target_id)})",
            parse_mode="HTML",
        )

    @dp.message(Command("warn"))
    async def cmd_warn(message: Message, bot: Bot, command: CommandObject) -> None:
        if not await ensure_level_action(message, bot, settings.db_path, min_level=1, command_name="warn"):
            return
        args = (command.args or "").strip()
        target_id, used_reply = await resolve_target_user_id(message, bot, args)
        if target_id is None:
            await message.answer("⚠️ Не удалось определить пользователя.", parse_mode="HTML")
            return
        reason = extract_reason_from_tokens(args, reply_used=used_reply, skip_tokens_without_reply=1, skip_tokens_with_reply=0)
        await db.add_warn(
            settings.db_path,
            chat_id=message.chat.id,
            user_id=target_id,
            reason=reason,
            created_by=message.from_user.id if message.from_user else 0,
            created_at=now_ts(),
        )
        await db.add_action_log(
            settings.db_path,
            chat_id=message.chat.id,
            actor_id=actor_id_or_zero(message),
            target_id=target_id,
            action="warn",
            details=reason,
            created_at=now_ts(),
        )
        total_warns = await db.count_warns(settings.db_path, message.chat.id, target_id)
        target_name = await display_name_for_user_with_bot(bot, message.chat.id, target_id)
        await message.answer(
            f"⚠️ <b>Выдано предупреждение</b>\n"
            f"👤 Пользователь: <b>{safe_text(target_name)}</b> ({as_code(target_id)})\n"
            f"📌 Всего предупреждений: <b>{total_warns}</b>\n"
            f"📝 Причина: <i>{safe_text(reason)}</i>",
            parse_mode="HTML",
        )

    @dp.message(Command("warns"))
    async def cmd_warns(message: Message, bot: Bot, command: CommandObject) -> None:
        if not await ensure_level_action(message, bot, settings.db_path, min_level=1, command_name="warns"):
            return
        args = (command.args or "").strip()
        target_id, _ = await resolve_target_user_id(message, bot, args)
        if target_id is None:
            await message.answer("⚠️ Не удалось определить пользователя.", parse_mode="HTML")
            return
        total_warns = await db.count_warns(settings.db_path, message.chat.id, target_id)
        target_name = await display_name_for_user_with_bot(bot, message.chat.id, target_id)
        await message.answer(
            f"📌 <b>Статистика предупреждений</b>\n"
            f"👤 Пользователь: <b>{safe_text(target_name)}</b> ({as_code(target_id)})\n"
            f"Количество: <b>{total_warns}</b>",
            parse_mode="HTML",
        )

    @dp.message(Command("logs"))
    async def cmd_logs(message: Message, bot: Bot, command: CommandObject) -> None:
        if not await ensure_level_action(message, bot, settings.db_path, min_level=1, command_name="logs"):
            return
        args = (command.args or "").strip()
        parts = args.split()
        if len(parts) < 2:
            await message.answer(
                "ℹ️ <b>Использование:</b>\n"
                "<code>/logs 1 [цель]</code>\n"
                "<code>/logs 2 [цель]</code>",
                parse_mode="HTML",
            )
            return
        log_type = parts[0]
        target_args = " ".join(parts[1:]).strip()
        target_id, _ = await resolve_target_user_id(message, bot, target_args)
        if target_id is None:
            await message.answer("⚠️ Не удалось определить пользователя.", parse_mode="HTML")
            return
        if log_type == "1":
            rows = await db.get_actor_logs(settings.db_path, message.chat.id, target_id, limit=30)
            title = "📘 <b>Логи типа 1</b> — действия пользователя над другими"
        elif log_type == "2":
            rows = await db.get_target_logs(settings.db_path, message.chat.id, target_id, limit=30)
            title = "📙 <b>Логи типа 2</b> — действия админов над пользователем"
        else:
            await message.answer("⚠️ Тип логов должен быть 1 или 2.", parse_mode="HTML")
            return
        target_name = await display_name_for_user_with_bot(bot, message.chat.id, target_id)
        if not rows:
            await message.answer(
                f"{title}\n"
                f"👤 Пользователь: <b>{safe_text(target_name)}</b> ({as_code(target_id)})\n\n"
                "Записей нет.",
                parse_mode="HTML",
            )
            return
        lines = [
            title,
            f"👤 Пользователь: <b>{safe_text(target_name)}</b> ({as_code(target_id)})",
            "",
        ]
        for idx, (_, actor_id, row_target_id, action, details, created_at) in enumerate(rows, start=1):
            actor_name = await display_name_for_user_with_bot(bot, message.chat.id, actor_id)
            row_target_name = await display_name_for_user_with_bot(bot, message.chat.id, row_target_id)
            lines.append(
                f"{idx}. <b>{safe_text(action)}</b> | "
                f"админ: <b>{safe_text(actor_name)}</b> ({as_code(actor_id)}) -> "
                f"цель: <b>{safe_text(row_target_name)}</b> ({as_code(row_target_id)})"
            )
            if details:
                lines.append(f"   └ детали: <i>{safe_text(details)}</i>")
            lines.append(f"   └ время: <code>{format_log_dt(created_at)}</code>")
        await message.answer("\n".join(lines), parse_mode="HTML")