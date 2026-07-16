from aiogram import Bot, Dispatcher, F, types
from aiogram.filters import Command, CommandObject
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, Message

from config import settings
import db
from utils import (
    as_code,
    user_name,
    now_ts,
    resolve_target_user_id,
    safe_text,
)

def setup(dp: Dispatcher) -> None:
    @dp.message(Command("stats"))
    async def cmd_stats(message: Message, bot: Bot, command: CommandObject) -> None:
        if message.chat.type not in ("group", "supergroup"):
            await message.answer("ℹ️ Команда доступна только в группе.")
            return
        args = (command.args or "").strip()
        if args:
            target_id, _ = await resolve_target_user_id(message, bot, args)
        elif message.reply_to_message and message.reply_to_message.from_user:
            target_id = message.reply_to_message.from_user.id
        else:
            target_id = message.from_user.id if message.from_user else None
        if target_id is None:
            await message.answer("⚠️ Не удалось определить пользователя.")
            return
        coins = await db.get_coins(settings.db_path, message.chat.id, target_id)
        nick = await db.get_nick(settings.db_path, message.chat.id, target_id)
        username = await db.get_username_by_user_id(settings.db_path, message.chat.id, target_id)
        if nick:
            name = nick
        elif username:
            name = f"@{username}"
        else:
            name = f"id:{target_id}"
        await message.answer(
            f"📊 <b>Статистика пользователя</b>\n"
            f"👤 Ник: <b>{safe_text(name)}</b>\n"
            f"🆔 ID: {as_code(target_id)}\n"
            f"🪙 Монетки: <b>{coins}</b>",
            parse_mode="HTML",
        )

    @dp.message(Command("pay"))
    async def cmd_pay(message: Message, bot: Bot, command: CommandObject) -> None:
        if message.chat.type not in ("group", "supergroup"):
            await message.answer("ℹ️ Команда доступна только в группе.")
            return
        if not message.from_user:
            return
        args = (command.args or "").strip()
        parts = args.split()
        target_id, used_reply = await resolve_target_user_id(message, bot, args)
        if target_id is None:
            await message.answer(
                "ℹ️ <b>Использование:</b>\n<code>/pay [цель] [сумма]</code>",
                parse_mode="HTML",
            )
            return
        if target_id == message.from_user.id:
            await message.answer("😅 Нельзя переводить монетки самому себе.")
            return
        amount_index = 0 if used_reply else 1
        if len(parts) <= amount_index or not parts[amount_index].isdigit():
            await message.answer(
                "⚠️ Укажите сумму.\nПример: <code>/pay @user 50</code>",
                parse_mode="HTML",
            )
            return
        amount = int(parts[amount_index])
        if amount <= 0:
            await message.answer("⚠️ Сумма должна быть больше нуля.")
            return
        chat_id = message.chat.id
        sender_id = message.from_user.id
        sender_balance = await db.get_coins(settings.db_path, chat_id, sender_id)
        if sender_balance < amount:
            await message.answer(
                f"❌ Недостаточно монеток. Ваш баланс: <b>{sender_balance}</b> 🪙",
                parse_mode="HTML",
            )
            return
        ok, sender_new, target_new = await db.transfer_coins(
            settings.db_path, chat_id, sender_id, target_id, amount
        )
        if not ok or target_new is None:
            await message.answer("❌ Не удалось выполнить перевод.")
            return
        sender_name = await user_name(bot, chat_id, sender_id)
        target_name = await user_name(bot, chat_id, target_id)
        await message.answer(
            f"💸 <b>Перевод выполнен</b>\n\n"
            f"👤 <b>{safe_text(sender_name)}</b> → <b>{safe_text(target_name)}</b>\n"
            f"🪙 Сумма: <b>{amount}</b>\n\n"
            f"💰 Балансы:\n"
            f"• {safe_text(sender_name)}: <b>{sender_new}</b> 🪙\n"
            f"• {safe_text(target_name)}: <b>{target_new}</b> 🪙",
            parse_mode="HTML",
        )

    @dp.message(Command("top"))
    async def cmd_top(message: Message, bot: Bot) -> None:
        if message.chat.type not in ("group", "supergroup"):
            await message.answer("ℹ️ Команда доступна только в группе.")
            return
        rows = await db.get_top_coins(settings.db_path, message.chat.id, limit=10)
        if not rows:
            await message.answer("📭 Пока никто не заработал монетки.", parse_mode="HTML")
            return
        lines = ["🏆 <b>Топ-10 по монеткам</b>", ""]
        medals = ("🥇", "🥈", "🥉")
        for index, (user_id, balance) in enumerate(rows, start=1):
            prefix = medals[index - 1] if index <= 3 else f"{index}."
            name = await user_name(bot, message.chat.id, user_id)
            lines.append(f"{prefix} <b>{safe_text(name)}</b> — <b>{balance}</b> 🪙")
        await message.answer("\n".join(lines), parse_mode="HTML")

    @dp.message(Command("bonus"))
    async def cmd_bonus(message: Message, bot: Bot) -> None:
        if message.chat.type not in ("group", "supergroup"):
            await message.answer("ℹ️ Команда доступна только в группе.")
            return
        if not message.from_user:
            return
        user_id = message.from_user.id
        chat_id = message.chat.id
        await db.ensure_user_has_coins(settings.db_path, chat_id, user_id)
        last_claim = await db.get_bonus_claim_ts(settings.db_path, chat_id, user_id)
        now = now_ts()
        cooldown = 86400
        if last_claim is not None and (now - last_claim) < cooldown:
            remaining = cooldown - (now - last_claim)
            hours = remaining // 3600
            minutes = (remaining % 3600) // 60
            await message.answer(
                f"⏳ Бонус ещё недоступен.\n"
                f"Подождите ещё <b>{hours} ч {minutes} мин</b>.",
                parse_mode="HTML",
            )
            return
        new_balance = await db.add_coins(settings.db_path, chat_id, user_id, 100)
        await db.set_bonus_claim_ts(settings.db_path, chat_id, user_id, now)
        await message.answer(
            f"🎁 <b>Бонус получен!</b>\n"
            f"🪙 +100 монеток\n"
            f"💰 Баланс: <b>{new_balance}</b> 🪙\n\n"
            f"Следующий бонус будет доступен через 24 часа.",
            parse_mode="HTML",
        )

    @dp.message(Command("duel"))
    async def cmd_duel(message: Message, bot: Bot, command: CommandObject) -> None:
        if message.chat.type not in ("group", "supergroup"):
            await message.answer("ℹ️ Команда доступна только в группе.")
            return
        if not message.from_user:
            return
        args = (command.args or "").strip()
        parts = args.split()
        target_id, used_reply = await resolve_target_user_id(message, bot, args)
        if target_id is None:
            await message.answer(
                "ℹ️ <b>Использование:</b>\n<code>/duel [цель] [ставка]</code>",
                parse_mode="HTML",
            )
            return
        if target_id == message.from_user.id:
            await message.answer("😅 Нельзя дуэлировать с самим собой!")
            return
        bet_index = 0 if used_reply else 1
        if len(parts) <= bet_index or not parts[bet_index].isdigit():
            await message.answer(
                "⚠️ Укажите ставку монеток.\nПример: <code>/duel @user 100</code>",
                parse_mode="HTML",
            )
            return
        bet = int(parts[bet_index])
        if bet <= 0:
            await message.answer("⚠️ Ставка должна быть положительным числом.")
            return
        sender_balance = await db.get_coins(settings.db_path, message.chat.id, message.from_user.id)
        if sender_balance < bet:
            await message.answer(
                f"❌ У вас недостаточно монеток. Баланс: <b>{sender_balance}</b> 🪙",
                parse_mode="HTML",
            )
            return
        target_balance = await db.get_coins(settings.db_path, message.chat.id, target_id)
        if target_balance < bet:
            target_name = await user_name(bot, message.chat.id, target_id)
            await message.answer(
                f"❌ У {safe_text(target_name)} недостаточно монеток для дуэли. Баланс: <b>{target_balance}</b> 🪙",
                parse_mode="HTML",
            )
            return
        sender_name = await user_name(bot, message.chat.id, message.from_user.id)
        target_name = await user_name(bot, message.chat.id, target_id)
        accept_button = InlineKeyboardButton(
            text="✅ Принять дуэль",
            callback_data=f"duel_accept:{message.from_user.id}:{target_id}:{bet}:{message.chat.id}",
        )
        cancel_button = InlineKeyboardButton(
            text="❌ Отказаться",
            callback_data=f"duel_cancel:{message.from_user.id}:{target_id}:{bet}:{message.chat.id}",
        )
        keyboard = InlineKeyboardMarkup(inline_keyboard=[[accept_button, cancel_button]])
        await message.answer(
            f"⚔️ <b>Дуэль!</b>\n\n"
            f"👤 <b>{safe_text(sender_name)}</b> бросает вызов <b>{safe_text(target_name)}</b>!\n"
            f"🪙 Ставка: <b>{bet}</b> монеток\n\n"
            f"{safe_text(target_name)}, примите вызов!",
            parse_mode="HTML",
            reply_markup=keyboard,
        )

    @dp.callback_query(F.data.startswith("duel_"))
    async def duel_callback(query: types.CallbackQuery, bot: Bot) -> None:
        if not query.data:
            return
        action, sender_id_str, target_id_str, bet_str, chat_id_str = query.data.split(":")
        sender_id = int(sender_id_str)
        target_id = int(target_id_str)
        bet = int(bet_str)
        chat_id = int(chat_id_str)
        if not query.from_user or query.from_user.id != target_id:
            await query.answer("⛔ Это не ваш вызов!", show_alert=True)
            return
        if action == "duel_cancel":
            await query.message.edit_text(
                f"{query.message.text}\n\n❌ Дуэль отклонена.",
                parse_mode="HTML",
            )
            await query.answer()
            return
        if action != "duel_accept":
            return
        ok, sender_new, target_new = await db.transfer_coins(
            settings.db_path, chat_id, sender_id, target_id, bet
        )
        if not ok:
            await query.answer("❌ Недостаточно монеток у инициатора дуэли!", show_alert=True)
            return
        sender_name = await user_name(bot, chat_id, sender_id)
        target_name = await user_name(bot, chat_id, target_id)
        await query.message.edit_text(
            f"⚔️ <b>Дуэль состоялась!</b>\n\n"
            f"👤 <b>{safe_text(sender_name)}</b> проиграл {bet} 🪙 → <b>{safe_text(target_name)}</b>\n\n"
            f"📊 Балансы:\n"
            f"👤 {safe_text(sender_name)}: <b>{sender_new}</b> 🪙\n"
            f"👤 {safe_text(target_name)}: <b>{target_new}</b> 🪙",
            parse_mode="HTML",
        )
        await query.answer("✅ Дуэль принята!", show_alert=True)