"""新增專案決策，保留原有工作、需求與驗收紀錄。"""

from alembic import op
import sqlalchemy as sa

revision = "0265dab31ff8"
down_revision = "8ea13df409ce"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "project_decisions",
        sa.Column("project_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("requester_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("owner_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("question", sa.String(), nullable=False),
        sa.Column("impact", sa.String(), nullable=False),
        sa.Column("options", sa.JSON(), nullable=False),
        sa.Column("due", sa.Date(), nullable=False),
        sa.Column("closed_by", sa.Uuid(as_uuid=False), nullable=True),
        sa.Column("closed_at", sa.DateTime(), nullable=True),
        sa.Column("choice", sa.Integer(), nullable=True),
        sa.Column("reason", sa.String(), nullable=True),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("organization_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["closed_by"],
            ["organization_memberships.id"],
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
        ),
        sa.ForeignKeyConstraint(
            ["owner_id"],
            ["organization_memberships.id"],
        ),
        sa.ForeignKeyConstraint(
            ["project_id"],
            ["projects.id"],
        ),
        sa.ForeignKeyConstraint(
            ["requester_id"],
            ["organization_memberships.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_project_decisions_closed_by"), "project_decisions", ["closed_by"], unique=False
    )
    op.create_index(
        op.f("ix_project_decisions_created_at"), "project_decisions", ["created_at"], unique=False
    )
    op.create_index(
        op.f("ix_project_decisions_organization_id"),
        "project_decisions",
        ["organization_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_project_decisions_owner_id"), "project_decisions", ["owner_id"], unique=False
    )
    op.create_index(
        op.f("ix_project_decisions_project_id"), "project_decisions", ["project_id"], unique=False
    )
    op.create_index(
        op.f("ix_project_decisions_requester_id"), "project_decisions", ["requester_id"], unique=False
    )


def downgrade():
    op.drop_index(op.f("ix_project_decisions_requester_id"), table_name="project_decisions")
    op.drop_index(op.f("ix_project_decisions_project_id"), table_name="project_decisions")
    op.drop_index(op.f("ix_project_decisions_owner_id"), table_name="project_decisions")
    op.drop_index(op.f("ix_project_decisions_organization_id"), table_name="project_decisions")
    op.drop_index(op.f("ix_project_decisions_created_at"), table_name="project_decisions")
    op.drop_index(op.f("ix_project_decisions_closed_by"), table_name="project_decisions")
    op.drop_table("project_decisions")
