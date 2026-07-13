from __future__ import annotations

from aiogram import Dispatcher

from . import moderation, economy, levels, nicks, general

def setup_routers(dp: Dispatcher) -> None:
    moderation.setup(dp)
    economy.setup(dp)
    levels.setup(dp)
    nicks.setup(dp)
    general.setup(dp)