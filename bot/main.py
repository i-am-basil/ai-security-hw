#!/usr/bin/env python3
"""Run the Telegram bot."""

import asyncio
import logging
import sys
from pathlib import Path

# Ensure project root is on sys.path
ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from aiogram import Bot, Dispatcher

from bot.handlers import router
from config import settings


async def main() -> None:
    logging.basicConfig(level=logging.INFO)

    if not settings.telegram_bot_token:
        raise SystemExit(
            "TELEGRAM_BOT_TOKEN is not set. Copy .env.example to .env and fill in values."
        )
    if not settings.openrouter_api_key:
        raise SystemExit("OPENROUTER_API_KEY is not set.")

    bot = Bot(token=settings.telegram_bot_token)
    dp = Dispatcher()
    dp.include_router(router)

    logging.info("Starting bot in %s mode", settings.defense_mode.value)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
