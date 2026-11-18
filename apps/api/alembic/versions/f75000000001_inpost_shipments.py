"""InPost ShipX shipments (label + tracking per order).

Revision ID: f75000000001
Revises: f74000000001
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "f75000000001"
down_revision: str | None = "f74000000001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "inpost_shipments",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("order_id", sa.Uuid(), nullable=False),
        sa.Column("shipx_id", sa.String(40), nullable=False),
        sa.Column("service", sa.String(40), nullable=False),
        sa.Column("tracking_number", sa.String(160), nullable=True),
        sa.Column("label_file_id", sa.Uuid(), nullable=True),
        sa.Column("created_by", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(
            ["order_id"],
            ["orders.id"],
            name=op.f("fk_inpost_shipments_order_id_orders"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["label_file_id"],
            ["stored_files.id"],
            name=op.f("fk_inpost_shipments_label_file_id_stored_files"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_inpost_shipments")),
        sa.UniqueConstraint("order_id", name=op.f("uq_inpost_shipments_order_id")),
    )
    op.create_index("ix_inpost_shipments_shipx_id", "inpost_shipments", ["shipx_id"])


def downgrade() -> None:
    op.drop_table("inpost_shipments")
