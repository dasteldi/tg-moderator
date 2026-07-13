from __future__ import annotations

from aiogram import Dispatcher, F, types
from aiogram.filters import Command
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, Message

from config import settings
import db
from utils import safe_text, as_code, start_keyboard, remember_user_from_message

def setup(dp: Dispatcher) -> None:
    @dp.message(Command("start"))
    async def cmd_start(message: Message, bot: types.Bot) -> None:
        me = await bot.get_me()
        await message.answer(
            "✨ <b>Привет! Я Moderator Bot</b>\n\n"
            "Помогу держать порядок в вашем чате.\nИспользуйте /help для помощи по командам.\n\n"
            "Нажмите кнопку ниже, чтобы добавить меня в чат 👇",
            parse_mode="HTML",
            reply_markup=start_keyboard(me.username or "BotFather"),
        )

    @dp.message(Command("help"))
    async def cmd_help(message: Message) -> None:
        await message.answer(
            "📚 <b>Справка по модерации</b>\n\n"
            "<b>Уровни доступа:</b>\n"
            "• <b>1</b> — /mute /unmute /warn /warns /snick /rnick /gnick /nlist\n"
            "• <b>2</b> — уровень 1 + /kick\n"
            "• <b>3</b> — уровень 2 + /ban /unban\n"
            "• <b>4</b> — владелец чата, выдает уровни\n\n"
            "<b>Команды:</b>\n"
            "• <code>/ban [цель] [причина]</code>\n"
            "• <code>/unban [цель]</code>\n"
            "• <code>/kick [цель] [причина]</code>\n"
            "• <code>/mute [цель] &lt;10m|2h|1d|минуты&gt; [причина]</code>\n"
            "• <code>/unmute [цель]</code>\n"
            "• <code>/warn [цель] [причина]</code>\n"
            "• <code>/warns [цель]</code>\n"
            "• <code>/setlevel [цель] &lt;0|1|2|3&gt;</code>\n"
            "• <code>/mylevel</code>\n"
            "• <code>/id</code>\n\n"
            "<b>Ники:</b>\n"
            "• <code>/snick [цель] [ник]</code>\n"
            "• <code>/rnick [цель]</code>\n"
            "• <code>/gnick [цель]</code>\n"
            "• <code>/nlist</code>\n\n"
            "<b>Логи:</b>\n"
            "• <code>/logs 1 [цель]</code>\n"
            "• <code>/logs 2 [цель]</code>\n\n"
            "<b>Экономика:</b>\n"
            "• <code>/stats [цель]</code>\n"
            "• <code>/bonus</code>\n"
            "• <code>/duel [цель] [ставка]</code>",
            parse_mode="HTML",
        )

    @dp.message(Command("id"))
    async def cmd_id(message: Message) -> None:
        if message.reply_to_message and message.reply_to_message.from_user:
            user = message.reply_to_message.from_user
            await message.answer(
                f"🆔 <b>ID пользователя {safe_text(user.full_name)}:</b> {as_code(user.id)}",
                parse_mode="HTML",
            )
            return
        if message.from_user:
            await message.answer(
                f"🆔 <b>Ваш ID:</b> {as_code(message.from_user.id)}",
                parse_mode="HTML",
            )

    @dp.message()
    async def cache_profiles(message: Message) -> None:
        await remember_user_from_message(message)