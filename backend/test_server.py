"""Playwright 專用暫存資料庫，僅綁定本機。"""

import os
import tempfile

import uvicorn


def main():
    with tempfile.TemporaryDirectory() as tmp:
        os.environ.update(
            DATABASE_URL="sqlite:///" + tmp + "/e2e.db",
            APP_ENV="development",
            DEMO_LOGIN="true",
            DEMO_AUTO_LOGIN="true",
            JIRA_WORKER_ENABLED="false",
            AI_MODE="mock",
            JIRA_MODE="mock",
        )
        os.environ.pop("DB_PASSWORD_FILE", None)
        from app.auth import bootstrap
        from app.db import Base, Session, engine
        from app.rc import models  # noqa: F401

        Base.metadata.create_all(engine)
        with Session() as s:
            bootstrap(s)
        try:
            uvicorn.run(
                "app.main:app",
                host="127.0.0.1",
                port=int(os.getenv("E2E_API_PORT", "8010")),
                log_level="warning",
            )
        finally:
            engine.dispose()


if __name__ == "__main__":
    main()
