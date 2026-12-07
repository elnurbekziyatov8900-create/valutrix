from __future__ import annotations

from aiogram.filters import BaseFilter
from aiogram.types import Message

from app.i18n import all_translations


class MenuButton(BaseFilter):
    """Matches a reply-keyboard button in any supported language."""

    def __init__(self, key: str) -> None:
        self.key = key

    async def __call__(self, message: Message) -> bool:
        return bool(message.text) and message.text in all_translations(self.key)


MENU_TEXT_KEYS = (
    "menu.premium",
    "menu.stars",
    "menu.gifts",
    "menu.all",
    "menu.orders",
    "menu.wallet",
    "menu.support",
    "menu.about",
)


def is_menu_or_command(text: str | None) -> bool:
    if not text:
        return False
    if text.startswith("/"):
        return True
    return any(text in all_translations(key) for key in MENU_TEXT_KEYS)


class NotMenu(BaseFilter):
    """For FSM inputs: lets menu buttons and commands fall through to their own handlers."""

    async def __call__(self, message: Message) -> bool:
        return not is_menu_or_command(message.text)
