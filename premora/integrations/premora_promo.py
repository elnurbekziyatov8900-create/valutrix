"""PREMORA promo client for partner bots (aiogram 3). Copy this single file into your bot.

What it does
------------
* Builds PREMORA deep links (``https://t.me/<premora>?start=source_<code>[_<campaign>]``) so every
  user a partner bot sends to PREMORA is attributed to that bot (first touch, never overwritten).
* Fetches the current promo (text, optional photo, button) from PREMORA's partner API and caches it.
  When PREMORA is unreachable it falls back to a built-in template — your bot never breaks.
* Sends the promo **only in private chats with users who are talking to your bot**, with a per-user
  frequency cap. It never posts to groups or channels and never broadcasts.

Usage
-----
    promo = PremoraPromo(
        premora_bot_username="premora_bot",
        source_code="birthday",                     # created in PREMORA /admin → Referral Sources
        api_url="https://premora.example.com",      # optional: enables admin-managed promo texts
        api_key=os.environ.get("PREMORA_API_KEY"),  # optional: from /admin → Referral Sources → API key
    )
    await promo.send(bot, message.chat.id, lang=message.from_user.language_code)
    ...
    await promo.close()  # on shutdown

Only aiogram (which bundles aiohttp) is required.
"""

from __future__ import annotations

import asyncio
import logging
import re
import time
from dataclasses import dataclass

import aiohttp
from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, LinkPreviewOptions

log = logging.getLogger("premora_promo")

_CODE_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,23}$")

FALLBACK_TEXT = {
    "en": "👑 <b>PREMORA</b> — Telegram Premium, Stars and Gifts in a couple of taps.\n"
    "<i>Premium Experience, Without Limits.</i>",
    "uz": "👑 <b>PREMORA</b> — Telegram Premium, Stars va sovg'alar bir necha bosishda.\n"
    "<i>Premium Experience, Without Limits.</i>",
    "ru": "👑 <b>PREMORA</b> — Telegram Premium, Stars и подарки в пару касаний.\n"
    "<i>Premium Experience, Without Limits.</i>",
}
FALLBACK_BUTTON = {"en": "🛍 Open PREMORA", "uz": "🛍 PREMORA'ni ochish", "ru": "🛍 Открыть PREMORA"}


def _lang(code: str | None) -> str:
    code = (code or "en")[:2].lower()
    return code if code in FALLBACK_TEXT else "en"


@dataclass(frozen=True, slots=True)
class Promo:
    text: str
    button_text: str
    button_url: str
    photo_url: str | None = None
    parse_mode: str = "HTML"
    from_api: bool = False

    def keyboard(self) -> InlineKeyboardMarkup:
        return InlineKeyboardMarkup(
            inline_keyboard=[[InlineKeyboardButton(text=self.button_text, url=self.button_url)]]
        )


class PremoraPromo:
    def __init__(
        self,
        *,
        premora_bot_username: str,
        source_code: str,
        api_url: str | None = None,
        api_key: str | None = None,
        cache_ttl: float = 600.0,
        min_interval_per_user: float = 3 * 24 * 3600.0,
        timeout: float = 4.0,
    ) -> None:
        source_code = source_code.strip().lower()
        if not _CODE_RE.match(source_code):
            raise ValueError("source_code must match [a-z0-9][a-z0-9-]{0,23}")
        self.premora_bot_username = premora_bot_username.lstrip("@")
        self.source_code = source_code
        self.api_url = api_url.rstrip("/") if api_url else None
        self.api_key = api_key
        self.cache_ttl = cache_ttl
        self.min_interval_per_user = min_interval_per_user
        self.timeout = aiohttp.ClientTimeout(total=timeout)
        self._session: aiohttp.ClientSession | None = None
        self._cache: dict[str, tuple[float, Promo]] = {}
        self._last_shown: dict[int, float] = {}
        self._lock = asyncio.Lock()

    # --- links ----------------------------------------------------------------
    def deep_link(self, campaign: str | None = None) -> str:
        """Attribution link that works offline (no API call)."""
        param = f"source_{self.source_code}"
        if campaign:
            campaign = campaign.strip().lower()
            if not _CODE_RE.match(campaign):
                raise ValueError("invalid campaign code")
            param += f"_{campaign}"
        return f"https://t.me/{self.premora_bot_username}?start={param}"

    def fallback(self, lang: str | None = None, campaign: str | None = None) -> Promo:
        code = _lang(lang)
        return Promo(FALLBACK_TEXT[code], FALLBACK_BUTTON[code], self.deep_link(campaign))

    # --- promo content ----------------------------------------------------------
    async def get_promo(self, lang: str | None = None) -> Promo:
        code = _lang(lang)
        cached = self._cache.get(code)
        if cached and time.monotonic() - cached[0] < self.cache_ttl:
            return cached[1]
        if not (self.api_url and self.api_key):
            return self.fallback(code)
        async with self._lock:
            cached = self._cache.get(code)
            if cached and time.monotonic() - cached[0] < self.cache_ttl:
                return cached[1]
            promo = await self._fetch(code)
            # Cache failures briefly as well, so an outage does not slow down every message.
            ttl_start = time.monotonic() if promo.from_api else time.monotonic() - self.cache_ttl + 60
            self._cache[code] = (ttl_start, promo)
            return promo

    async def _fetch(self, lang: str) -> Promo:
        assert self.api_url and self.api_key
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(timeout=self.timeout)
        try:
            async with self._session.get(
                f"{self.api_url}/api/v1/promo", params={"lang": lang}, headers={"X-Premora-Key": self.api_key}
            ) as resp:
                if resp.status != 200:
                    log.warning("premora promo api returned %s", resp.status)
                    return self.fallback(lang)
                data = await resp.json()
            button = data.get("button") or {}
            url = str(button.get("url") or data.get("deep_link") or "")
            if not url.startswith("https://"):
                return self.fallback(lang)
            return Promo(
                text=str(data["text"]),
                button_text=str(button.get("text") or FALLBACK_BUTTON[lang]),
                button_url=url,
                photo_url=data.get("photo_url") or None,
                parse_mode=str(data.get("parse_mode") or "HTML"),
                from_api=True,
            )
        except (aiohttp.ClientError, TimeoutError, ValueError, KeyError) as exc:
            log.warning("premora promo api unavailable: %s", exc)
            return self.fallback(lang)

    # --- delivery -----------------------------------------------------------------
    def can_show(self, user_id: int) -> bool:
        last = self._last_shown.get(user_id)
        return last is None or time.monotonic() - last >= self.min_interval_per_user

    async def send(self, bot: Bot, chat_id: int, *, lang: str | None = None, force: bool = False) -> bool:
        """Show the promo to a user in a private chat. Returns True when a message was sent.

        ``chat_id`` must be the private chat of a user who is currently interacting with your bot
        (private chat ids are positive). Group/channel ids are refused.
        """
        if chat_id <= 0:
            log.debug("premora promo refused for non-private chat %s", chat_id)
            return False
        if not force and not self.can_show(chat_id):
            return False
        promo = await self.get_promo(lang)
        try:
            if promo.photo_url:
                await bot.send_photo(
                    chat_id,
                    promo.photo_url,
                    caption=promo.text[:1024],
                    parse_mode=promo.parse_mode,
                    reply_markup=promo.keyboard(),
                )
            else:
                await bot.send_message(
                    chat_id,
                    promo.text,
                    parse_mode=promo.parse_mode,
                    reply_markup=promo.keyboard(),
                    link_preview_options=LinkPreviewOptions(is_disabled=True),
                )
        except TelegramAPIError as exc:
            log.warning("premora promo not delivered: %s", exc)
            return False
        self._last_shown[chat_id] = time.monotonic()
        if len(self._last_shown) > 100_000:  # keep memory bounded
            cutoff = time.monotonic() - self.min_interval_per_user
            self._last_shown = {k: v for k, v in self._last_shown.items() if v >= cutoff}
        return True

    async def close(self) -> None:
        if self._session is not None and not self._session.closed:
            await self._session.close()
