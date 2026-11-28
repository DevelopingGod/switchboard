"""Private projects (M4.5a-2, ADR 0020)

Revision ID: 0013
Revises: 0012
Create Date: 2026-11-28

- `projects.private`: when on, everything for that project stays on this machine — only local agents and
  local model aliases, no paid overflow, no cloud fallbacks. Enforced in the router (app/jobs.py), not
  only in the UI. Off for every existing project.
"""

import sqlalchemy as sa
from alembic import op

revision = "0013"
down_revision = "0012"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "projects",
        sa.Column("private", sa.Boolean, nullable=False, server_default=sa.false()),
    )


def downgrade() -> None:
    op.drop_column("projects", "private")
