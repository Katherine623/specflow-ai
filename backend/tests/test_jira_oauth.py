"""只用記憶體與暫存目錄，不讀取使用者的憑證，不會發送外部請求。"""

import copy
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import parse_qs, urlparse

import pytest

from app import jira_oauth as j

CLOUD = "11111111-1111-1111-1111-111111111111"
ORIGIN = "https://api.atlassian.com/ex/jira/" + CLOUD
SITE = "https://qa-lab.atlassian.net"
WHO = {
    "url": ORIGIN,
    "base": SITE,
    "pid": "123",
    "user": "tester",
    "key": "QA",
    "issue": "QA-1",
    "org": "primary",
}
API = ORIGIN + "/rest/api/3/"


@pytest.fixture(autouse=True)
def box(tmp_path, monkeypatch):
    store = {
        "oauthapp": {"who": WHO, "client_id": "fixture", "client_secret": "fixture"},
        "oauthjira": {
            "who": WHO,
            "status": "ok",
            "rotations": 2,
            "expires": time.time() + 3600,
            "access": "before",
            "refresh": "initial",
        },
    }
    monkeypatch.setattr(j, "directory", lambda: tmp_path)
    for name, value in {
        "JIRA_BASE_URL": SITE,
        "JIRA_CLOUD_ID": CLOUD,
        "JIRA_PROJECT_KEY": "QA",
        "JIRA_PROJECT_ID": "123",
        "JIRA_ACCOUNT_ID": "tester",
        "JIRA_VERIFY_ISSUE": "QA-1",
        "LIVE_ORG": "primary",
    }.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setattr(j, "get", lambda key: copy.deepcopy(store.get(key)))
    monkeypatch.setattr(j, "put", lambda key, value: store.update({key: copy.deepcopy(value)}))
    monkeypatch.setattr(j, "PENDING", {})
    monkeypatch.setattr(
        j.httpx.HTTPTransport,
        "handle_request",
        lambda *_: pytest.fail("Network denied"),
    )
    return store


def test_state_and_site():
    url, cookie = j.start()
    query = parse_qs(urlparse(url).query)
    assert query["selectedIds"] == [CLOUD]
    assert "offline_access" in query["scope"][0]
    state = query["state"][0]
    with pytest.raises(j.AuthProblem):
        j.consume(state, "different-session")
    j.consume(state, cookie)
    with pytest.raises(j.AuthProblem):
        j.consume(state, cookie)


def test_expired_state():
    url, cookie = j.start()
    state = parse_qs(urlparse(url).query)["state"][0]
    j.PENDING[state] = (0, j.PENDING[state][1])
    with pytest.raises(j.AuthProblem):
        j.consume(state, cookie)


def test_refresh_once_even_with_concurrency(box, monkeypatch):
    box["oauthjira"]["expires"] = 1
    calls = []

    def rotate(**kwargs):
        calls.append(kwargs["refresh_token"])
        time.sleep(0.02)
        return {"access": "after", "refresh": "rotated", "expires": time.time() + 3600}

    monkeypatch.setattr(j, "exchange", rotate)
    with ThreadPoolExecutor(max_workers=5) as pool:
        assert list(pool.map(lambda _: j.token(), range(5))) == ["after"] * 5
    assert calls == ["initial"]
    assert box["oauthjira"]["refresh"] == "rotated"
    assert j.token(rejected="before") == "after"
    assert calls == ["initial"]


def test_revoked_access_requires_consent(box, monkeypatch):
    box["oauthjira"]["expires"] = 0

    def revoke(**_):
        raise j.AuthProblem("reconnect")

    monkeypatch.setattr(j, "exchange", revoke)
    with pytest.raises(j.AuthProblem):
        j.token()
    assert box["oauthjira"]["status"] == "reconnect"
    with pytest.raises(j.AuthProblem):
        j.token()


def test_temporary_failure_keeps_usable_access(box, monkeypatch):
    box["oauthjira"]["expires"] = time.time() + 120

    def unavailable(**_):
        raise j.AuthProblem("temporary")

    monkeypatch.setattr(j, "exchange", unavailable)
    assert j.token() == "before"
    assert box["oauthjira"]["retry"] > time.time()
    box["oauthjira"]["expires"] = 1
    with pytest.raises(j.AuthProblem):
        j.token()


def test_post_never_retried():
    count = []

    def reject(req):
        count.append(req.method)
        return j.httpx.Response(401)

    with j.httpx.Client(auth=j.JiraAuth(), transport=j.httpx.MockTransport(reject)) as c:
        res = c.post(API + "issue", json={"fields": {"project": {"key": "QA"}}})
    assert res.status_code == 401 and count == ["POST"]


def test_renew_on_401_get(box, monkeypatch):
    def rotate(**_):
        return {"access": "after", "refresh": "rotated", "expires": time.time() + 3600}

    monkeypatch.setattr(j, "exchange", rotate)

    def verify(req):
        return j.httpx.Response(200 if req.headers["Authorization"] == "Bearer after" else 401)

    with j.httpx.Client(auth=j.JiraAuth(), transport=j.httpx.MockTransport(verify)) as c:
        assert c.get(API + "issue/QA-1").status_code == 200
    assert box["oauthjira"]["rotations"] == 3


@pytest.mark.parametrize(
    "url",
    [
        "https://example.invalid/",
        "issue/OTHER-1",
        "project/OTHER",
        "mypermissions?projectKey=OTHER",
        "search/jql?jql=project%3DOTHER",
        "issue/QA-1/transitions",
    ],
)
def test_limits(url):
    with j.httpx.Client(base_url=API, auth=j.JiraAuth()) as c:
        with pytest.raises(j.httpx.RequestError):
            c.get(url)
        with pytest.raises(j.httpx.RequestError):
            c.post("issue", json={"fields": {"project": {"key": "OTHER"}}})


def test_rejected_binding_does_not_replace_working_pair(box, monkeypatch):
    before = box["oauthjira"].copy()
    url, cookie = j.start()
    state = parse_qs(urlparse(url).query)["state"][0]
    monkeypatch.setattr(j, "exchange", lambda **_: {"access": "invalid"})

    def mismatch(*_):
        raise j.AuthProblem("identity")

    monkeypatch.setattr(j, "verify", mismatch)
    with pytest.raises(j.AuthProblem):
        j.finish(state, cookie, "invalid-code")
    assert before == box["oauthjira"]


def test_oauth_binds_live_client_and_ignores_old_credentials(box, monkeypatch):
    from app import jira_client

    monkeypatch.setenv("JIRA_AUTH_MODE", "oauth")
    monkeypatch.setenv("JIRA_EMAIL", "old@example.invalid")
    monkeypatch.setenv("JIRA_API_TOKEN", "old")
    assert jira_client.configured()
    with jira_client.client({"jira": "Live", "project_key": "QA"}) as c:
        assert str(c.base_url) == API and isinstance(c.auth, j.JiraAuth)
    with pytest.raises(j.httpx.RequestError):
        jira_client.client({"jira": "Live", "project_key": "OTHER"})
    monkeypatch.setenv("LIVE_ORG", "another")
    with pytest.raises(j.AuthProblem):
        j.token()


def test_callback_verifies_both_token_pairs(box, monkeypatch):
    url, cookie = j.start()
    state = parse_qs(urlparse(url).query)["state"][0]
    seen = []

    def exchange(**grant):
        seen.append(grant["grant_type"])
        return {
            "access": "trial-" + str(len(seen)),
            "refresh": "pair-" + str(len(seen)),
            "expires": time.time() + 3600,
        }

    def read(client, url, **kwargs):
        assert client.headers["Authorization"] == "Bearer trial-" + str(len(seen))
        replies = {
            j.RESOURCE: [{"id": CLOUD, "url": SITE, "scopes": j.SCOPES}],
            API + "myself": {"active": True, "accountId": "tester"},
            API + "project/QA": {"key": "QA", "id": "123"},
            API + "mypermissions": {
                "permissions": {
                    k: {"havePermission": True} for k in ("BROWSE_PROJECTS", "CREATE_ISSUES")
                }
            },
            API + "issue/QA-1": {"key": "QA-1", "fields": {"project": {"id": "123"}}},
        }
        return j.httpx.Response(200, json=replies[url])

    monkeypatch.setattr(j, "exchange", exchange)
    monkeypatch.setattr(j.httpx.Client, "get", read)
    j.finish(state, cookie, "temporary-code")
    assert seen == ["authorization_code", "refresh_token"]
    assert box["oauthjira"]["refresh"] == "pair-2"


def test_windows_protected_storage(tmp_path, monkeypatch):
    import os

    from app import jira_oauth_store as store

    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    if os.name != "nt":
        with pytest.raises(OSError):
            store.directory()
        return
    secret = {"refresh": "temporary-test-only"}
    store.put("oauthjira", secret)
    assert store.get("oauthjira") == secret
    assert b"temporary-test-only" not in (store.directory() / "oauthjira.dpapi").read_bytes()
