"""Studio images: the gallery (M5a, ADR 0026)

Revision ID: 0015
Revises: 0014
Create Date: 2026-12-04

- `media_items`: one row per generated image. The bytes live in the data folder
  (`<data>/media/items/<sha256>.<ext>` plus a WebP thumbnail), never in the DB. `batch` groups the images
  of one Generate; `request_id` links the routed request (Activity, "Why this?"); `cost_usd` is this
  image's share.
  Listed newest first with keyset paging on (created_at, id).
"""

import sqlalchemy as sa
from alembic import op

revision = "0015"
down_revision = "0014"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "media_items",
        sa.Column("id", sa.BigInteger, primary_key=True),
        sa.Column(
            "request_id", sa.BigInteger, sa.ForeignKey("requests.id", ondelete="SET NULL"), nullable=True
        ),
        sa.Column("batch", sa.String(32), nullable=False),
        sa.Column("kind", sa.String(16), nullable=False, server_default="image"),
        sa.Column("prompt", sa.Text, nullable=False),
        sa.Column("private", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("provider", sa.String(64), nullable=False),
        sa.Column("model", sa.String(128), nullable=False),
        sa.Column("aspect", sa.String(8), nullable=True),
        sa.Column("width", sa.Integer, nullable=False),
        sa.Column("height", sa.Integer, nullable=False),
        sa.Column("seed", sa.BigInteger, nullable=True),
        sa.Column("steps", sa.Integer, nullable=True),
        sa.Column("mime", sa.String(32), nullable=False),
        sa.Column("bytes", sa.Integer, nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("cost_usd", sa.Numeric(12, 6), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_media_items_page", "media_items", [sa.text("created_at DESC"), sa.text("id DESC")])
    op.create_index("ix_media_items_request", "media_items", ["request_id"])


def downgrade() -> None:
    op.drop_index("ix_media_items_request", table_name="media_items")
    op.drop_index("ix_media_items_page", table_name="media_items")
    op.drop_table("media_items")
