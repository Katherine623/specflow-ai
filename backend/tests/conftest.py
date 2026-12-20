import os
import tempfile

folder = tempfile.TemporaryDirectory()
os.environ.update(
    APP_ENV="development",
    DEMO_LOGIN="true",
    JIRA_WORKER_ENABLED="false",
    AI_MODE="mock",
    JIRA_MODE="mock",
    DATABASE_URL=os.getenv("TEST_DATABASE_URL", "sqlite:///" + folder.name + "/test.db"),
)
os.environ.pop("DB_PASSWORD_FILE", None)
import pytest
from fastapi.testclient import TestClient

from app.auth import bootstrap
from app.db import Base, Session, engine
from app.main import app


@pytest.fixture
def client():
    Base.metadata.create_all(engine)
    with Session() as s:
        bootstrap(s)
    with TestClient(app) as c:
        yield c


@pytest.fixture
def access(client):
    accounts = client.get("/api/accounts").json()

    def login(role="PM", org="a"):
        account = next(a for a in accounts if a["slug"] == org and a["role"] == role)
        t = client.post("/api/demo-login", json={"id": account["id"]}).json()["token"]
        return {"Authorization": "Bearer " + t}

    return login


@pytest.fixture
def pm(access):
    return access()


def pytest_sessionfinish(session, exitstatus):
    engine.dispose()
    folder.cleanup()
