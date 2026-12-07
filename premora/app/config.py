"""Application configuration loaded from environment variables."""

from __future__ import annotations

from functools import lru_cache
from typing import Annotated, Literal

from pydantic import AliasChoices, Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

STARS_CURRENCY = "XTR"
SHOP_CURRENCY = "UZS"  # wallet, prices and orders are whole so'm
SUPPORTED_LANGUAGES = ("en", "uz", "ru")


def normalize_database_url(value: str) -> str:
    """Railway/Heroku expose ``postgres://`` URLs; SQLAlchemy async needs the asyncpg driver."""
    if value.startswith("postgres://"):
        value = "postgresql://" + value[len("postgres://") :]
    if value.startswith("postgresql://"):
        value = "postgresql+asyncpg://" + value[len("postgresql://") :]
    return value


def _split_ints(value: object) -> object:
    if isinstance(value, str):
        parts = [p.strip() for p in value.replace(";", ",").split(",")]
        return [int(p) for p in parts if p]
    if isinstance(value, int):
        return [value]
    return value


class Settings(BaseSettings):
    """All runtime configuration. Secrets are never logged (SecretStr)."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # --- Telegram -------------------------------------------------------
    bot_token: SecretStr
    bot_username: str = Field(description="Bot username without @, used to build deep links")
    admin_user_ids: Annotated[list[int], NoDecode] = Field(default_factory=list)

    # --- Infrastructure ---------------------------------------------------
    database_url: str
    redis_url: str | None = None
    db_pool_size: int = 10
    db_max_overflow: int = 10
    db_echo: bool = False

    environment: Literal["development", "production", "test"] = "development"
    log_level: str = "INFO"
    log_json: bool = True

    # --- Web server (health checks, partner API, optional webhook) -------
    web_host: str = "0.0.0.0"  # noqa: S104 - container must listen on all interfaces
    port: int = 8080
    webhook_base_url: str | None = None
    webhook_path: str = "/telegram/webhook"
    webhook_secret: SecretStr | None = None
    partner_api_enabled: bool = True

    # --- Mini App -----------------------------------------------------------
    webapp_url: str | None = None
    webapp_dist_dir: str = "webapp/dist"
    init_data_max_age_seconds: int = Field(default=86_400, ge=60)

    # --- Top-up providers (enabled only when configured) ----------------------
    payme_merchant_id: str | None = None
    payme_key: SecretStr | None = None
    payme_test_mode: bool = False
    click_service_id: int | None = None
    click_merchant_id: int | None = None
    click_secret_key: SecretStr | None = None
    click_merchant_user_id: int | None = None

    # --- Business rules ---------------------------------------------------
    default_language: Literal["en", "uz", "ru"] = "en"
    order_expiry_minutes: int = Field(default=30, ge=5, le=1440)
    max_open_orders_per_user: int = Field(default=5, ge=1, le=50)
    wallet_topup_options: Annotated[list[int], NoDecode] = Field(
        default_factory=lambda: [50, 100, 250, 500, 1000]
    )
    wallet_max_topup: int = Field(default=100_000, ge=1)
    # Catalog prices for Stars, Premium and gifts: so'm one Star costs us, then the markup on top.
    # STAR_PRICE / PRICE_MARKUP_PERCENT; the older GIFT_* names still work.
    star_price: int = Field(
        default=250, ge=1, le=100_000, validation_alias=AliasChoices("star_price", "gift_star_price")
    )
    markup_percent: int = Field(
        default=15,
        ge=0,
        le=500,
        validation_alias=AliasChoices("price_markup_percent", "markup_percent", "gift_markup_percent"),
    )
    support_username: str | None = None

    # --- Anti-abuse ---------------------------------------------------------
    rate_limit_updates: int = Field(default=6, ge=1)
    rate_limit_window_seconds: int = Field(default=3, ge=1)
    partner_api_rate_limit_per_minute: int = Field(default=120, ge=1)

    @field_validator("admin_user_ids", "wallet_topup_options", mode="before")
    @classmethod
    def _parse_int_list(cls, value: object) -> object:
        return _split_ints(value)

    @field_validator("bot_username")
    @classmethod
    def _strip_at(cls, value: str) -> str:
        return value.strip().lstrip("@")

    @field_validator("support_username")
    @classmethod
    def _strip_support_at(cls, value: str | None) -> str | None:
        return value.strip().lstrip("@") if value else None

    @field_validator("database_url")
    @classmethod
    def _normalize_db_url(cls, value: str) -> str:
        return normalize_database_url(value)

    @field_validator("wallet_topup_options")
    @classmethod
    def _validate_topups(cls, value: list[int]) -> list[int]:
        if not value or any(v <= 0 for v in value):
            raise ValueError("wallet_topup_options must contain positive integers")
        return sorted(set(value))

    @property
    def use_webhook(self) -> bool:
        return bool(self.webhook_base_url)

    @property
    def webhook_url(self) -> str:
        assert self.webhook_base_url
        return self.webhook_base_url.rstrip("/") + self.webhook_path

    def is_admin(self, user_id: int | None) -> bool:
        return user_id is not None and user_id in self.admin_user_ids


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()  # values come from the environment
