from __future__ import annotations

import asyncio
import logging

from aiogram import Bot

from config import settings
import db
from utils import now_ts
from moderation import unmute_permissions

async def auto_unmute_worker(bot: Bot) -> None:
    while True:
        try:
            expired = await db.get_expired_mutes(settings.db_path, now_ts())
            for chat_id, user_id in expired:
                try:
                    await bot.restrict_chat_member(
                        chat_id=chat_id,
                        user_id=user_id,
                        permissions=unmute_permissions(),
                    )
                    await db.delete_mute(settings.db_path, chat_id, user_id)
                except Exception:
                    logging.exception("Failed to auto-unmute user %s in chat %s", user_id, chat_id)
        except Exception:
            logging.exception("Auto-unmute worker failure")
        await asyncio.sleep(settings.mute_check_interval)