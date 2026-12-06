"""Tiny dictionary-based i18n (en / uz / ru). English is the fallback for missing keys."""

from __future__ import annotations

from functools import lru_cache
from typing import Any

from app.i18n.locales.en import TEXTS as EN
from app.i18n.locales.ru import TEXTS as RU
from app.i18n.locales.uz import TEXTS as UZ
from app.logger import get_logger

log = get_logger(__name__)

LOCALES: dict[str, dict[str, str]] = {"en": EN, "uz": UZ, "ru": RU}
LANGUAGE_NAMES = {"en": "🇬🇧 English", "uz": "🇺🇿 O'zbekcha", "ru": "🇷🇺 Русский"}
DIVIDER = "━━━━━━━━━━━━━━━━━━"


class Translator:
    __slots__ = ("lang",)

    def __init__(self, lang: str) -> None:
        self.lang = lang if lang in LOCALES else "en"

    def __call__(self, key: str, **params: Any) -> str:
        template = LOCALES[self.lang].get(key) or EN.get(key)
        if template is None:
            log.warning("i18n.missing_key", key=key, lang=self.lang)
            return key
        params.setdefault("divider", DIVIDER)
        try:
            return template.format(**params)
        except (KeyError, IndexError, ValueError):
            log.warning("i18n.format_failed", key=key, lang=self.lang)
            return template


@lru_cache(maxsize=256)
def all_translations(key: str) -> frozenset[str]:
    """Every localized variant of ``key`` — used to match reply-keyboard buttons in any language."""
    return frozenset(texts[key] for texts in LOCALES.values() if key in texts)


__all__ = ["DIVIDER", "LANGUAGE_NAMES", "LOCALES", "Translator", "all_translations"]
