from contextlib import nullcontext

from alembic import context
from app.db import Base, engine
from app.rc import models  # noqa: F401

# 受審核的升級和結構檢查共用外層交易。一般 CLI 仍自行建立連線。
shared = context.config.attributes.get("connection")
with (nullcontext(shared) if shared is not None else engine.connect()) as connection:
    context.configure(connection=connection, target_metadata=Base.metadata, compare_type=True)
    with context.begin_transaction():
        context.run_migrations()
