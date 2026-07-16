from aiogram import Dispatcher, F, types
from aiogram.filters import Command
from aiogram.types import ChatMemberUpdated, Message

from moderation import GROUP_CHAT_TYPES
from utils import safe_text, as_code, start_keyboard, remember_user_from_message, cache_user

def setup(dp: Dispatcher) -> None:
    @dp.message(Command("start"))
    async def cmd_start(message: Message, bot: types.Bot) -> None:
        me = await bot.get_me()
        await message.answer(
            "✨ <b>Добро пожаловать!</b>\nПомогу защитить ваш чат.\n\n"
            "Добавить в чат:",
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
            "• <code>/pay [цель] [сумма]</code>\n"
            "• <code>/top</code>\n"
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

    @dp.message(F.new_chat_members)
    async def on_new_member(message: Message) -> None:
        if not message.new_chat_members:
            return
        for user in message.new_chat_members:
            await cache_user(message.chat.id, user)

    @dp.chat_member()
    async def on_chat_member(event: ChatMemberUpdated) -> None:
        if event.chat.type not in GROUP_CHAT_TYPES:
            return
        await cache_user(event.chat.id, event.new_chat_member.user)

    @dp.message()
    async def cache_profiles(message: Message) -> None:
        await remember_user_from_message(message)