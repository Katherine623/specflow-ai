"""獨立的本機空白工作區預覽。資料只保存在本機 SQLite。"""

import os
from pathlib import Path


def prepare():
    root = Path(__file__).resolve().parents[1]
    os.environ.update(
        APP_ENV="development",
        DEMO_LOGIN="false",
        DEMO_AUTO_LOGIN="false",
        LOCAL_SIGNUP="false",
        LOCAL_SINGLE_USER="true",
        LOCAL_PREVIEW_DATA="true",
        LOCAL_ORG_NAME="Northstar Commerce",
        LOCAL_OWNER_NAME="Program Owner",
        JIRA_WORKER_ENABLED="false",
        GITHUB_WORKER_ENABLED="false",
        AI_MODE="disabled",
        JIRA_MODE="mock",
        PYTHON_DOTENV_DISABLED="1",
        JIRA_TIMEZONE="Asia/Taipei",
        WEB_ROOT=str(root / "frontend/dist"),
        HIDE_API_DOCS="true",
    )
    for key in (
        "DB_PASSWORD_FILE",
        "SPECFLOW_LAMBDA",
        "ANALYSIS_QUEUE_URL",
        "ADMIN_TOKEN",
        "OPENAI_API_KEY",
        "JIRA_API_TOKEN",
    ):
        os.environ.pop(key, None)
    folder = root / ".local/empty-workspace"
    folder.mkdir(exist_ok=True, parents=True)
    file = folder / "preview.sqlite3"
    os.environ["DATABASE_URL"] = "sqlite:///" + str(file)
    from app.auth import bootstrap
    from app.db import Base, Session, engine
    from app.main import app as application

    if engine.url.database != str(file) or file.is_symlink():
        raise RuntimeError("Expected a dedicated preview file")
    Base.metadata.create_all(engine)
    with Session() as s:
        bootstrap(s)
    return application


if __name__ == "__main__":
    import uvicorn

    prepare()
    uvicorn.run("app.main:app", host="127.0.0.1", port=5188, log_level="warning")
