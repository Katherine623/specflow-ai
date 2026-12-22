"""Jira Cloud OAuth 2.0。授權綁定至單一組織、站台、使用者及專案。"""

import hashlib
import hmac
import json
import os
import re
import secrets
import threading
import time
from contextlib import contextmanager
from urllib.parse import urlencode

import httpx

from .db import env
from .jira_oauth_store import directory, get, put

LOCAL = "http://127.0.0.1:5962"

CALLBACK = LOCAL + "/jira/callback"
ENDPOINT = "https://auth.atlassian.com/oauth/token"
RESOURCE = "https://api.atlassian.com/oauth/token/accessible-resources"
SCOPES = ("read:jira-work", "read:jira-user", "write:jira-work")
MUTEX = threading.Lock()
PENDING = {}


class AuthProblem(Exception):
    """只包含固定代號，不傳遞 HTTP 內容或憑證。"""


@contextmanager
def exclusive():
    with MUTEX, (directory() / "oauth.lock").open("a+b") as f:
        if os.name != "nt":
            # 供跨平台測試替換密鑰存放區。正式密鑰檔僅支援 Windows。
            import fcntl

            fcntl.flock(f.fileno(), fcntl.LOCK_EX)
            yield
            return
        import msvcrt

        f.seek(0)
        for _ in range(140):
            try:
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
                break
            except OSError:
                time.sleep(0.25)
        else:
            raise AuthProblem("busy")
        try:
            yield
        finally:
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)


def binding():
    base = env("JIRA_BASE_URL", "").rstrip("/")
    cloud = env("JIRA_CLOUD_ID", "")
    key = env("JIRA_PROJECT_KEY", "")
    pid = env("JIRA_PROJECT_ID", "")
    user = env("JIRA_ACCOUNT_ID", "")
    issue = env("JIRA_VERIFY_ISSUE", "")
    org = env("LIVE_ORG", "primary")
    if not re.fullmatch(r"https://[a-zA-Z0-9-]+\.atlassian\.net", base):
        raise AuthProblem("site")
    if not re.fullmatch(r"[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}", cloud):
        raise AuthProblem("origin")
    if not re.fullmatch(r"[A-Z][A-Z0-9_]*", key) or not re.fullmatch(r"[0-9]+", pid):
        raise AuthProblem("project")
    if not user or not org or not re.fullmatch(key + r"-[1-9][0-9]*", issue):
        raise AuthProblem("identity")
    return {
        "base": base,
        "url": "https://api.atlassian.com/ex/jira/" + cloud,
        "pid": pid,
        "user": user,
        "key": key,
        "org": org,
        "issue": issue,
    }


def credentials():
    app = get("oauthapp")
    if not app or app.get("who") != binding():
        raise AuthProblem("configuration")
    return {k: app[k] for k in ("client_id", "client_secret")}


def start():
    who = binding()
    state, cookie = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
    with MUTEX:
        now = time.time()
        for key in list(PENDING):
            if PENDING[key][0] < now:
                PENDING.pop(key)
        if len(PENDING) >= 12:
            raise AuthProblem("busy")
        PENDING[state] = (now + 900, hashlib.sha256(cookie.encode()).digest())
    query = urlencode(
        {
            "audience": "api.atlassian.com",
            "client_id": credentials()["client_id"],
            "scope": " ".join((*SCOPES, "offline_access")),
            "redirect_uri": CALLBACK,
            "response_type": "code",
            "prompt": "consent",
            "state": state,
            "selectedIds": who["url"].rsplit("/", 1)[1],
        }
    )
    return "https://auth.atlassian.com/authorize?" + query, cookie


def consume(state, cookie):
    with MUTEX:
        entry = PENDING.get(state)
        if (
            not entry
            or entry[0] < time.time()
            or not hmac.compare_digest(entry[1], hashlib.sha256(cookie.encode()).digest())
        ):
            raise AuthProblem("state")
        PENDING.pop(state)


def exchange(**grant):
    app = credentials()
    try:
        r = httpx.post(
            ENDPOINT,
            json={**app, **grant},
            timeout=16,
            trust_env=False,
            follow_redirects=False,
        )
        if r.status_code != 200:
            if r.status_code in (400, 401, 403):
                raise AuthProblem("reconnect")
            raise AuthProblem("temporary")
        value = r.json()
        lifetime = int(value["expires_in"])
        if lifetime < 120 or value.get("token_type", "Bearer").lower() != "bearer":
            raise AuthProblem("reply")
        for key in ("access_token", "refresh_token"):
            if not isinstance(value[key], str) or not re.fullmatch(r"[!-~]{16,32000}", value[key]):
                raise AuthProblem("reply")
        return {
            "access": value["access_token"],
            "refresh": value["refresh_token"],
            "expires": int(time.time()) + lifetime,
        }
    except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError):
        raise AuthProblem("temporary") from None


def verify(pair, who):
    key = who["key"]
    headers = {
        "Authorization": "Bearer " + pair["access"],
        "Accept": "application/json",
    }
    with httpx.Client(headers=headers, timeout=16, trust_env=False, follow_redirects=False) as client:

        def read(url, error, params=None):
            res = client.get(url, params=params)
            if res.status_code != 200:
                raise AuthProblem(error)
            return res.json()

        cloud = who["url"].rsplit("/", 1)[1]
        sites = read(RESOURCE, "resources")
        matching = [
            x
            for x in sites
            if x.get("id") == cloud
            and x.get("url", "").rstrip("/") == who["base"]
            and set(SCOPES) <= set(x.get("scopes", []))
        ]
        if not matching or any(
            x.get("id") != cloud and "read:jira-work" in x.get("scopes", []) for x in sites
        ):
            raise AuthProblem("site")
        base = who["url"] + "/rest/api/3/"
        me = read(base + "myself", "identity")
        if not me.get("active") or me.get("accountId") != who["user"]:
            raise AuthProblem("identity")
        proj = read(base + "project/" + key, "project")
        if proj["key"] != key or str(proj["id"]) != who["pid"]:
            raise AuthProblem("project")
        perms = ["BROWSE_PROJECTS", "CREATE_ISSUES"]
        rights = read(
            base + "mypermissions",
            "permissions",
            {"permissions": ",".join(perms), "projectKey": key},
        )["permissions"]
        if not all(rights[name]["havePermission"] for name in perms):
            raise AuthProblem("permissions")
        issue = read(base + "issue/" + who["issue"], "issue", {"fields": "project,status"})
        if issue["key"] != who["issue"] or str(issue["fields"]["project"]["id"]) != who["pid"]:
            raise AuthProblem("issue")


def finish(state, cookie, code):
    consume(state, cookie)
    if not re.fullmatch(r"[!-~]{8,8192}", code):
        raise AuthProblem("cancelled")
    with exclusive():
        who = binding()
        first = exchange(grant_type="authorization_code", code=code, redirect_uri=CALLBACK)
        verify(first, who)
        # 在啟用前實際換發，驗證新的一對權杖可用。任何一步失敗都不會改寫原連線。
        renewed = exchange(grant_type="refresh_token", refresh_token=first["refresh"])
        if renewed["refresh"] == first["refresh"]:
            raise AuthProblem("rotation")
        verify(renewed, who)
        put(
            "oauthjira",
            {
                **renewed,
                "who": who,
                "status": "ok",
                "at": int(time.time()),
                "rotations": 1,
            },
        )


def token(rejected=None):
    with exclusive():
        pair = get("oauthjira")
        if not pair or pair["who"] != binding() or pair["status"] == "reconnect":
            raise AuthProblem("reconnect")
        now = time.time()
        if pair["expires"] > now + 300 and (not rejected or rejected != pair["access"]):
            return pair["access"]
        if pair.get("retry", 0) > now:
            if not rejected and pair["expires"] > now + 15:
                return pair["access"]
            raise AuthProblem("temporary")
        try:
            updated = exchange(grant_type="refresh_token", refresh_token=pair["refresh"])
        except AuthProblem as err:
            pair["status"] = "reconnect" if str(err) == "reconnect" else "temporary"
            attempts = pair["failures"] = pair.get("failures", 0) + 1
            pair["retry"] = int(now) + min(30 * 2 ** min(attempts - 1, 4), 300)
            put("oauthjira", pair)
            if pair["status"] == "temporary" and not rejected and pair["expires"] > now + 15:
                return pair["access"]
            raise
        put(
            "oauthjira",
            {
                **updated,
                "who": pair["who"],
                "status": "ok",
                "at": int(time.time()),
                "rotations": pair["rotations"] + 1,
            },
        )
        return updated["access"]


def allowed(request, who):
    key = who["key"]
    prefix = who["url"] + "/rest/api/3/"
    if not str(request.url).startswith(prefix):
        return False
    path = str(request.url)[len(prefix) :].split("?", 1)[0]
    if request.method == "POST" and path == "issue":
        try:
            fields = json.loads(request.content)["fields"]
            return fields["project"] == {"key": key}
        except (ValueError, TypeError, KeyError):
            return False
    if request.method != "GET":
        return False
    if path in ("myself", "project/" + key):
        return True
    if path == "mypermissions":
        return (
            request.url.params.get_list("projectKey") == [key] and "projectId" not in request.url.params
        )
    if path == "search/jql":
        jql = request.url.params.get_list("jql")
        pattern = r'project = "' + key + r'" AND labels = "sf-[0-9a-fA-F-]{36}"'
        return len(jql) == 1 and bool(re.fullmatch(pattern, jql[0]))
    return bool(
        re.fullmatch("issue/" + key + r"-[1-9][0-9]*", path)
        or re.fullmatch("issue/createmeta/" + key + r"/issuetypes(?:/[0-9]+)?", path)
    )


class JiraAuth(httpx.Auth):
    requires_request_body = True

    def auth_flow(self, request):
        try:
            who = binding()
            if not allowed(request, who):
                raise AuthProblem("origin")
            access = token()
            request.headers["Authorization"] = "Bearer " + access
            response = yield request
            if response.status_code == 401 and request.method == "GET":
                request.headers["Authorization"] = "Bearer " + token(rejected=access)
                response = yield request
                if response.status_code == 401:
                    with exclusive():
                        pair = get("oauthjira")
                        if request.headers["Authorization"] == "Bearer " + pair["access"]:
                            put("oauthjira", {**pair, "status": "reconnect"})
        except (AuthProblem, OSError, KeyError, TypeError, ValueError):
            raise httpx.RequestError("Jira connection requires attention", request=request) from None
