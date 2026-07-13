from __future__ import annotations

import logging
from aiogram import Bot, Dispatcher

from config import settings
from handlers import setup_routers

logging.basicConfig(level=logging.INFO)
dp = Dispatcher()
bot = Bot(token=settings.bot_token)

setup_routers(dp)