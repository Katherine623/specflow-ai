"""Separate forecasts from scheduled dates."""

import sqlalchemy as sa
from alembic import op

revision = "8ea13df409ce"
down_revision = "7d2b4c3a1e90"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("work_tasks", sa.Column("forecast_due", sa.Date(), nullable=True))
    op.add_column("work_tasks", sa.Column("remaining_days", sa.Integer(), nullable=True))


def downgrade():
    op.drop_column("work_tasks", "remaining_days")
    op.drop_column("work_tasks", "forecast_due")
