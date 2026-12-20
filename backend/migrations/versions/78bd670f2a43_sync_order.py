"""每張工單獨立同步序號，避免系統時鐘校正造成排序錯誤。"""
from alembic import op
import sqlalchemy as sa

revision = "78bd670f2a43"
down_revision = "74a83f7e1234"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("jira_snapshots", sa.Column("run_number", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("jira_sync_runs", sa.Column("ordinal", sa.Integer(), nullable=False, server_default="0"))
    op.execute("""WITH ranked AS (
        SELECT id, ROW_NUMBER() OVER (PARTITION BY issue_id ORDER BY created_at,id) AS pos
        FROM jira_sync_runs
    ) UPDATE jira_sync_runs SET ordinal=(SELECT pos FROM ranked WHERE ranked.id=jira_sync_runs.id)""")
    op.execute("""UPDATE jira_snapshots SET run_number=(
        SELECT COUNT(*) FROM jira_sync_runs r WHERE r.issue_id=jira_snapshots.issue_id)""")
    op.create_index("uq_sync_run_ordinal","jira_sync_runs",["issue_id","ordinal"],unique=True)


def downgrade():
    op.drop_index("uq_sync_run_ordinal",table_name="jira_sync_runs")
    op.drop_column("jira_sync_runs","ordinal")
    op.drop_column("jira_snapshots","run_number")
