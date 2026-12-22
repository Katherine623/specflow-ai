import httpx
import pytest
from fastapi import HTTPException

from app.jira import validate
from app.jira_client import client

LIVE = {"jira": "Live", "project_key": "QA"}
SITE = "https://local-lab.atlassian.net"
ORIGIN = "https://api.atlassian.com/ex/jira/11111111-1111-1111-1111-111111111111"


def test_jira_scoped_api(monkeypatch):
    monkeypatch.setenv("JIRA_BASE_URL", SITE)
    monkeypatch.setenv("JIRA_API_ORIGIN", ORIGIN)
    monkeypatch.setenv("JIRA_EMAIL", "test@example.invalid")
    monkeypatch.setenv("JIRA_API_TOKEN", "in-memory-fixture")
    with client(LIVE) as c:
        assert str(c.base_url) == ORIGIN + "/rest/api/3/"
        assert not c.follow_redirects
    for value in [SITE + ".invalid", ORIGIN + "/../", ORIGIN.replace("https:", "http:"), ORIGIN + "@x"]:
        monkeypatch.setenv("JIRA_API_ORIGIN", value)
        with pytest.raises(HTTPException) as e:
            client(LIVE)
        assert e.value.status_code == 422


def test_jira_localized_issue_type():
    types = [
        {"id": "11", "name": "工作", "untranslatedName": "Task"},
        {"id": "12", "name": "子工作", "untranslatedName": "Task", "subtask": True},
    ]

    def reply(request):
        assert request.method == "GET"
        path = request.url.path
        if path.endswith("/mypermissions"):
            names = ["BROWSE_PROJECTS", "CREATE_ISSUES"]
            data = {"permissions": {name: {"havePermission": True} for name in names}}
        elif path.endswith("/issuetypes"):
            data = {"issueTypes": types}
        elif path.endswith("/issuetypes/11"):
            names = ["summary", "description", "labels", "priority"]
            data = {"fields": [{"fieldId": k} for k in names]}
        else:
            assert path.endswith(("/myself", "/project/QA"))
            data = {}
        return httpx.Response(200, json=data)

    with httpx.Client(base_url=ORIGIN + "/rest/api/3/", transport=httpx.MockTransport(reply)) as c:
        assert validate(c, "QA", "Task", "Medium") == "11"
        types.append({"id": "13", "name": "Task"})
        with pytest.raises(HTTPException) as e:
            validate(c, "QA", "Task", "Medium")
        assert e.value.status_code == 422
