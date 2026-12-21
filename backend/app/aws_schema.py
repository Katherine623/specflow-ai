"""僅供遷移函式使用。既有站台不得重跑帳號初始化、資料回填或密碼設定。"""

from alembic import command
from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import inspect

PREVIOUS = "7d2b4c3a1e90"
TARGET = "8ea13df409ce"


def review(engine, event):
    check_only = event == {"action": "inspect-schema"}
    if not check_only and event != {"action": "upgrade-schema", "from": PREVIOUS, "to": TARGET}:
        raise ValueError("Unreviewed migration")
    config = Config("alembic.ini")
    scripts = ScriptDirectory.from_config(config)
    if scripts.get_current_head() != TARGET or scripts.get_revision(TARGET).down_revision != PREVIOUS:
        raise RuntimeError("Migration package differs from review")
    with engine.begin() as conn:
        if conn.dialect.name != "postgresql":
            raise RuntimeError("PostgreSQL required")
        conn.exec_driver_sql("SET LOCAL lock_timeout = '5s'")
        conn.exec_driver_sql("SET LOCAL statement_timeout = '40s'")
        if check_only:
            conn.exec_driver_sql("SET TRANSACTION READ ONLY")
        else:
            conn.exec_driver_sql("LOCK TABLE alembic_version IN EXCLUSIVE MODE")
        config.attributes["connection"] = conn
        current = MigrationContext.configure(conn).get_current_revision()
        if current not in (PREVIOUS, TARGET):
            raise RuntimeError("Unexpected database revision")
        if not check_only and current == PREVIOUS:
            command.upgrade(config, TARGET)
        revision = MigrationContext.configure(conn).get_current_revision()
        if revision == TARGET:
            command.check(config)
        elif not check_only:
            raise RuntimeError("Upgrade did not reach target")
        columns = {col["name"] for col in inspect(conn).get_columns("work_tasks")}
        forecast = {"forecast_due", "remaining_days"} & columns
        expected = {"forecast_due", "remaining_days"} if revision == TARGET else set()
        if forecast != expected:
            raise RuntimeError("Task schema drift")
        return {"revision": revision, "changed": current != revision}
