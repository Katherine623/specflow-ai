"""Add project rollback confirmation."""

import sqlalchemy as sa
from alembic import op

revision = "7d2b4c3a1e90"
down_revision = "30d44ce07a18"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "project_plans",
        sa.Column(
            "rollback_confirmed",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )


def downgrade():
    op.drop_column("project_plans", "rollback_confirmed")
