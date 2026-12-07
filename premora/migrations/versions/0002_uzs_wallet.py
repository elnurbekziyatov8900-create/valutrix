"""switch the shop to UZS and add top-up payment columns

Revision ID: 0002_uzs_wallet
Revises: 0001_initial
Create Date: 2026-12-07 09:00:00+00:00

The wallet and all prices become whole so'm. Existing Stars money is never converted:
the upgrade refuses to run while any wallet holds Stars or a Stars order is still open.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002_uzs_wallet"
down_revision: str | None = "0001_initial"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

CURRENCY_TABLES = ("products", "product_variants", "orders", "payments", "transactions")
OPEN_STATUSES = "('PENDING','WAITING_FOR_PAYMENT','PAID','PROCESSING')"


def upgrade() -> None:
    bind = op.get_bind()
    users = bind.execute(sa.text("SELECT count(*) FROM users WHERE balance > 0")).scalar_one()
    orders = bind.execute(
        sa.text(f"SELECT count(*) FROM orders WHERE currency = 'XTR' AND status IN {OPEN_STATUSES}")
    ).scalar_one()
    if users or orders:
        raise RuntimeError(
            "Refusing to switch to UZS: Stars wallet balances or open Stars orders exist "
            f"(users={users}, orders={orders}). Refund them first."
        )

    for table in CURRENCY_TABLES:
        op.alter_column(table, "currency", server_default="UZS")
    op.execute("UPDATE products SET is_active = false WHERE currency = 'XTR'")
    op.execute("UPDATE product_variants SET is_active = false WHERE currency = 'XTR'")

    op.add_column("payments", sa.Column("provider", sa.String(length=16), nullable=True))
    op.add_column("payments", sa.Column("provider_tx_id", sa.String(length=64), nullable=True))
    op.add_column(
        "payments",
        sa.Column(
            "provider_data",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default="{}",
            nullable=False,
        ),
    )
    op.add_column("payments", sa.Column("receipt_file_id", sa.String(length=256), nullable=True))
    op.add_column("payments", sa.Column("reviewed_by", sa.BigInteger(), nullable=True))
    op.add_column("payments", sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("payments", sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("payments", sa.Column("cancel_reason", sa.String(length=255), nullable=True))
    op.create_unique_constraint("uq_payments_provider_tx", "payments", ["provider", "provider_tx_id"])


def downgrade() -> None:
    op.drop_constraint("uq_payments_provider_tx", "payments", type_="unique")
    for column in (
        "cancel_reason",
        "expires_at",
        "reviewed_at",
        "reviewed_by",
        "receipt_file_id",
        "provider_data",
        "provider_tx_id",
        "provider",
    ):
        op.drop_column("payments", column)
    for table in CURRENCY_TABLES:
        op.alter_column(table, "currency", server_default="XTR")
