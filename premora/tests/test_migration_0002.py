"""Migration 0002: switch the shop to UZS without silently converting Stars money."""

from __future__ import annotations

import asyncio
import os
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import asyncpg
import pytest
from alembic import command
from alembic.config import Config

from app.utils.text import money

BASE_URL = os.environ.get("TEST_DATABASE_URL", "postgresql://premora:premora@localhost/premora_test")
SERVER_URL = BASE_URL.rsplit("/", 1)[0]
DB_NAME = "premora_migcheck"
DB_URL = f"{SERVER_URL}/{DB_NAME}"
ROOT = Path(__file__).resolve().parent.parent


def _run(coro: Any) -> Any:
    return asyncio.run(coro)


async def _admin(sql: str) -> None:
    conn = await asyncpg.connect(f"{SERVER_URL}/postgres")
    try:
        await conn.execute(sql)
    finally:
        await conn.close()


async def _exec(sql: str) -> None:
    conn = await asyncpg.connect(DB_URL)
    try:
        await conn.execute(sql)
    finally:
        await conn.close()


def scalar(sql: str) -> Any:
    async def go() -> Any:
        conn = await asyncpg.connect(DB_URL)
        try:
            return await conn.fetchval(sql)
        finally:
            await conn.close()

    return _run(go())


def _config() -> Config:
    cfg = Config(str(ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(ROOT / "migrations"))
    cfg.attributes["database_url"] = DB_URL
    return cfg


def upgrade(rev: str) -> None:
    command.upgrade(_config(), rev)


def downgrade(rev: str) -> None:
    command.downgrade(_config(), rev)


@pytest.fixture
def migdb() -> Iterator[None]:
    _run(_admin(f'DROP DATABASE IF EXISTS "{DB_NAME}" WITH (FORCE)'))
    _run(_admin(f'CREATE DATABASE "{DB_NAME}"'))
    upgrade("0001_initial")
    _run(
        _exec(
            "INSERT INTO product_categories (slug, name) VALUES ('stars', 'Stars');"
            "INSERT INTO products (category_id, name, currency, delivery_method) "
            "SELECT id, 'Old stars', 'XTR', 'MANUAL' FROM product_categories;"
            "INSERT INTO users (user_id, first_name, first_seen_at, last_seen_at) "
            "VALUES (1, 'A', now(), now());"
        )
    )
    yield
    _run(_admin(f'DROP DATABASE IF EXISTS "{DB_NAME}" WITH (FORCE)'))


def test_money_format() -> None:
    assert money(10250) == "10 250 so'm"
    assert money(0) == "0 so'm"
    assert money(1_000_000) == "1 000 000 so'm"


def test_upgrade_sets_uzs_defaults_and_deactivates_xtr(migdb: None) -> None:
    upgrade("0002_uzs_wallet")
    assert scalar("select is_active from products") is False
    default = scalar(
        "select column_default from information_schema.columns "
        "where table_name='orders' and column_name='currency'"
    )
    assert default == "'UZS'::character varying"
    assert (
        scalar(
            "select count(*) from information_schema.columns "
            "where table_name='payments' and column_name in "
            "('provider','provider_tx_id','provider_data','receipt_file_id','reviewed_by',"
            "'reviewed_at','expires_at','cancel_reason')"
        )
        == 8
    )


def test_upgrade_refuses_when_wallet_has_stars(migdb: None) -> None:
    _run(_exec("UPDATE users SET balance = 10"))
    with pytest.raises(Exception, match="Stars wallet balances"):
        upgrade("0002_uzs_wallet")


def test_downgrade_roundtrip(migdb: None) -> None:
    upgrade("0002_uzs_wallet")
    downgrade("0001_initial")
    assert (
        scalar(
            "select count(*) from information_schema.columns "
            "where table_name='payments' and column_name='provider'"
        )
        == 0
    )
    upgrade("0002_uzs_wallet")
