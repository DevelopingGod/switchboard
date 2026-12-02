"""Switchboard runs the tests; phase routing (M4.5b, ADRs 0023/0024)

Revision ID: 0014
Revises: 0013
Create Date: 2026-12-02

- `projects.tests`: the project's test command (an argv, run without a shell) and whether its tests may use
  the network (off unless you turn it on). Null = Switchboard doesn't run tests for this project.
- `jobs.tests`: the latest test run Switchboard did for the job, next to the agent's own claim.
- `jobs.phases`: for a workflow job, who took each step and why (the role list in order, who was skipped).
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0014"
down_revision = "0013"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("projects", sa.Column("tests", JSONB, nullable=True))
    op.add_column("jobs", sa.Column("tests", JSONB, nullable=True))
    op.add_column("jobs", sa.Column("phases", JSONB, nullable=True))


def downgrade() -> None:
    op.drop_column("jobs", "phases")
    op.drop_column("jobs", "tests")
    op.drop_column("projects", "tests")
