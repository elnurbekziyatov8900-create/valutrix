"""The drop-in client used by partner bots (integrations/premora_promo.py)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from aiogram import Bot
from aiogram.methods import SendMessage
from aiohttp.test_utils import TestServer

from app.services.container import AppContext, Services
from app.web.server import build_web_app
from tests.conftest import ADMIN_ID, RecordingSession

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "integrations"))
from premora_promo import PremoraPromo


def test_deep_links_and_validation() -> None:
    promo = PremoraPromo(premora_bot_username="@premora_bot", source_code="Birthday")
    assert promo.deep_link() == "https://t.me/premora_bot?start=source_birthday"
    assert promo.deep_link("ny2027") == "https://t.me/premora_bot?start=source_birthday_ny2027"
    with pytest.raises(ValueError):
        PremoraPromo(premora_bot_username="x", source_code="bad code!")
    with pytest.raises(ValueError):
        promo.deep_link("<script>")


async def test_send_only_private_and_capped(bot: Bot, bot_session: RecordingSession) -> None:
    promo = PremoraPromo(premora_bot_username="premora_bot", source_code="ielts")
    assert await promo.send(bot, -100123456, lang="uz") is False  # groups/channels refused
    assert await promo.send(bot, 555, lang="uz") is True
    assert await promo.send(bot, 555, lang="uz") is False  # frequency cap
    assert await promo.send(bot, 555, lang="uz", force=True) is True  # explicit user request
    sent = [m for m in bot_session.requests if isinstance(m, SendMessage)]
    assert len(sent) == 2 and all(m.chat_id == 555 for m in sent)
    assert "PREMORA" in (sent[0].text or "")


async def test_fallback_when_api_unreachable() -> None:
    promo = PremoraPromo(
        premora_bot_username="premora_bot",
        source_code="grandmaster",
        api_url="http://127.0.0.1:9",
        api_key="pk_x",
        timeout=0.5,
    )
    result = await promo.get_promo("ru")
    await promo.close()
    assert not result.from_api
    assert result.button_url == "https://t.me/premora_bot?start=source_grandmaster"


async def test_fetches_promo_from_premora(ctx: AppContext, services: Services) -> None:
    source = await services.referrals.create_source("grandmaster", "GM", None, actor_id=ADMIN_ID)
    key = await services.referrals.rotate_api_key(source.id, actor_id=ADMIN_ID)
    async with TestServer(build_web_app(ctx)) as server:
        promo = PremoraPromo(
            premora_bot_username="premora_test_bot",
            source_code="grandmaster",
            api_url=str(server.make_url("")),
            api_key=key,
        )
        result = await promo.get_promo("en")
        await promo.close()
    assert result.from_api
    assert result.button_url == "https://t.me/premora_test_bot?start=source_grandmaster"
