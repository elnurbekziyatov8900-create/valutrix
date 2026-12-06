"""Example: wiring PREMORA into an existing partner bot (Birthday / IELTS / Grandmaster ...).

Run standalone for a quick test:
    BOT_TOKEN=... PREMORA_BOT=premora_bot PREMORA_SOURCE=birthday python partner_bot.py

In a real bot, copy ``premora_promo.py`` next to your code and add the three marked pieces.
"""

from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path

from aiogram import Bot, Dispatcher, F, Router
from aiogram.filters import Command, CommandStart
from aiogram.types import Message

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from premora_promo import PremoraPromo

# (1) one client per bot process
promo = PremoraPromo(
    premora_bot_username=os.environ.get("PREMORA_BOT", "premora_bot"),
    source_code=os.environ.get("PREMORA_SOURCE", "birthday"),
    api_url=os.environ.get("PREMORA_API_URL"),  # e.g. https://premora.up.railway.app
    api_key=os.environ.get("PREMORA_API_KEY"),  # from PREMORA /admin → Referral Sources → API key
)

router = Router()
router.message.filter(F.chat.type == "private")  # promos are for private chats only


@router.message(CommandStart())
async def start(message: Message) -> None:
    await message.answer("Hi! This is the partner bot. Send me anything.")


# (2) an explicit entry point users can open any time — never rate limited
@router.message(Command("premium"))
async def premium(message: Message, bot: Bot) -> None:
    lang = message.from_user.language_code if message.from_user else None
    await promo.send(bot, message.chat.id, lang=lang, force=True)


# (3) a soft, frequency-capped mention after the bot has delivered its own value
@router.message(F.text)
async def main_feature(message: Message, bot: Bot) -> None:
    await message.answer("🎉 Here is your result!")  # <- the partner bot's real work
    lang = message.from_user.language_code if message.from_user else None
    await promo.send(bot, message.chat.id, lang=lang)  # at most once per 3 days per user


async def main() -> None:
    bot = Bot(os.environ["BOT_TOKEN"])
    dp = Dispatcher()
    dp.include_router(router)
    try:
        await dp.start_polling(bot)
    finally:
        await promo.close()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
