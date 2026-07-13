from __future__ import annotations

import asyncio
import contextlib

from bot import dp, bot, settings
from workers import auto_unmute_worker
import db

async def main() -> None:
    await db.init_db(settings.db_path)
    worker = asyncio.create_task(auto_unmute_worker(bot))
    try:
        await dp.start_polling(bot)
    finally:
        worker.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await worker

if __name__ == "__main__":
    asyncio.run(main())