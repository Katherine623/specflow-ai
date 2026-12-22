"""私人工作區手動確認的 Bedrock 工作，與需求審核分開。"""

from alembic import op
import sqlalchemy as sa

revision = "9c21ae7d47a6"
down_revision = "0265dab31ff8"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "advice_jobs",
        sa.Column("id", sa.Uuid(as_uuid=False), primary_key=True),
        sa.Column(
            "organization_id", sa.Uuid(as_uuid=False), sa.ForeignKey("organizations.id"), nullable=False
        ),
        sa.Column(
            "member_id",
            sa.Uuid(as_uuid=False),
            sa.ForeignKey("organization_memberships.id"),
            nullable=False,
        ),
        sa.Column("kind", sa.String(), nullable=False),
        sa.Column("state", sa.String(), nullable=False),
        sa.Column("data", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )
    for column in ("organization_id", "member_id", "created_at"):
        op.create_index("ix_advice_jobs_" + column, "advice_jobs", [column])


def downgrade():
    op.drop_table("advice_jobs")
