"""獨立的本機操作預覽。一天一個範例檔，不會清空或重設舊檔。"""

import os
from pathlib import Path


def prepare():
    root = Path(__file__).resolve().parents[1]
    os.environ.update(
        APP_ENV="development",
        DEMO_LOGIN="true",
        DEMO_AUTO_LOGIN="true",
        JIRA_WORKER_ENABLED="false",
        GITHUB_WORKER_ENABLED="false",
        AI_MODE="mock",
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
    from datetime import datetime
    from zoneinfo import ZoneInfo

    folder = root / ".local/workday"
    folder.mkdir(exist_ok=True, parents=True)
    day = datetime.now(ZoneInfo("Asia/Taipei")).date()
    file = folder / f"preview-{day}.sqlite3"
    os.environ["DATABASE_URL"] = "sqlite:///" + str(file)
    from app.auth import bootstrap
    from app.db import Base, Session, engine
    from app.rc.workday import create_samples

    if engine.url.database != str(file) or file.is_symlink():
        raise RuntimeError("Expected a dedicated preview file")
    Base.metadata.create_all(engine)
    with Session() as s:
        bootstrap(s)
        create_samples(s)


if __name__ == "__main__":
    import uvicorn

    prepare()
    uvicorn.run("app.main:app", host="127.0.0.1", port=5188, log_level="warning")
