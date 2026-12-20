import re
from datetime import timedelta
from typing import Literal
from uuid import UUID

import httpx
from fastapi import APIRouter, HTTPException

from .auth import DB, Editor, check, log
from .db import Integration, Issue, Org, env, now
from .requests import Rev, current, find, info, modes, scoped

router = APIRouter()
PRIORITY = {
    "Must Have": "High",
    "Should Have": "Medium",
    "Could Have": "Low",
    "Won't Have This Release": "Lowest",
}


class Create(Rev):
    confirm: bool
    scenario: Literal["success", "failure", "forbidden", "timeout", "lost"] = "success"


class Reconcile(Rev):
    verified_absent: bool = False


def target(settings):
    base = env("JIRA_BASE_URL", "").rstrip("/") if settings["jira"] == "Live" else "mock://local"
    key = settings["project_key"]
    check(re.fullmatch(r"[A-Z][A-Z0-9_]*", key), "Invalid project key", 422)
    check(
        base == "mock://local" or re.fullmatch(r"https://[a-zA-Z0-9-]+\.atlassian\.net", base),
        "Invalid Jira Cloud URL",
        422,
    )
    return base + "/" + key


def client(settings):
    return httpx.Client(
        base_url=target(settings).rsplit("/", 1)[0] + "/rest/api/3/",
        auth=(env("JIRA_EMAIL"), env("JIRA_API_TOKEN")),
        timeout=12,
    )


def metadata(c, path, key):
    values = []
    for _ in range(20):
        response = (
            c.get(path, params={"startAt": len(values), "maxResults": 100}).raise_for_status().json()
        )
        page = response.get(key, response.get("values", []))
        values.extend(page)
        if len(values) >= response.get("total", len(values)):
            return values
        if not page:
            break
    raise ValueError("Incomplete metadata")


def validate(c, key, kind, priority):
    c.get("myself").raise_for_status()
    c.get("project/" + key).raise_for_status()
    perms = ["BROWSE_PROJECTS", "CREATE_ISSUES"]
    result = (
        c.get("mypermissions", params={"projectKey": key, "permissions": ",".join(perms)})
        .raise_for_status()
        .json()
    )
    check(all(result["permissions"][x]["havePermission"] for x in perms), "Jira permission denied", 403)
    path = "issue/createmeta/" + key + "/issuetypes"
    types = metadata(c, path, "issueTypes")
    tid = next((t["id"] for t in types if not t.get("subtask") and t["name"] == kind), None)
    check(tid, "Issue type unavailable", 422)
    fields = metadata(c, path + "/" + tid, "fields")
    names = {"project", "issuetype", "summary", "description", "labels", "priority"}
    required = {f["fieldId"] for f in fields if f.get("required") and not f.get("hasDefaultValue")}
    check(required <= names, "Missing required fields " + ", ".join(sorted(required - names)), 422)
    check(
        names - {"project", "issuetype"} <= {f["fieldId"] for f in fields},
        "Jira fields unavailable",
        422,
    )
    priorities = next(f for f in fields if f["fieldId"] == "priority").get("allowedValues", [])
    check(not priorities or priority in [p["name"] for p in priorities], "Priority unavailable", 422)
    return tid


@router.get("/jira/test")
def test_connection(s: DB, m: Editor, issue_type: str = "Task"):
    settings = modes(s, m)
    target(settings)
    if settings["jira"] == "Live":
        try:
            with client(settings) as c:
                validate(c, settings["project_key"], issue_type, "Medium")
        except (httpx.HTTPError, KeyError, ValueError) as e:
            raise HTTPException(502, "Jira validation failed") from e
    log(s, m, "connection-test", **settings)
    s.commit()
    return settings


def preview(v, settings):
    data = v.result
    j = data["jira"]
    marker = "sf-" + v.id
    lines = [j["content"], data["story"]["content"], "Functional requirements"]
    lines.extend(f["id"] + " · " + f["content"] for f in data["functional"])
    lines.append("Acceptance criteria")
    lines.extend(a["fr_id"] + " · " + a["content"] for a in data["criteria"])
    return dict(
        summary=j["summary"],
        description="\n".join(lines),
        labels=[*j["labels"], marker],
        marker=marker,
        priority=PRIORITY[data["priority"]["value"]],
        issue_type=j["issue_type"],
        **settings,
    )


@router.get("/requirements/{rid}/preview")
def get_preview(rid: UUID, s: DB, m: Editor):
    r = find(s, m, rid)
    v = current(s, r)
    check(v.result, "Analysis required", 409)
    return preview(v, modes(s, m))


def payload(p, tid):
    parts = [
        {"type": "paragraph", "content": [{"type": "text", "text": line}]}
        for line in p["description"].splitlines()
        if line.strip()
    ]
    return {
        "fields": {
            "project": {"key": p["project_key"]},
            "issuetype": {"id": tid},
            "summary": p["summary"],
            "description": {"type": "doc", "version": 1, "content": parts},
            "labels": p["labels"],
            "priority": {"name": p["priority"]},
        }
    }


def event(s, m, r, i, action):
    data = {
        "mode": i.mode,
        "marker": i.marker,
        "key": i.key,
        "version": r.version,
        "attempt": i.attempts,
        "status": i.status,
    }
    s.add(
        Integration(organization_id=m.organization_id, requirement_id=r.id, event=action, details=data)
    )
    log(s, m, action, r, **data)


def finish(s, m, r, i, key=None, error=None, unknown=False):
    r.status = i.status = "Jira Created" if key else "Jira Unknown" if unknown else "Jira Failed"
    i.key = key
    if key:
        i.url = i.remote.rsplit("/", 1)[0] + "/browse/" + key
    r.error = error
    event(s, m, r, i, r.status)
    s.commit()
    return info(s, m, r)


def mock_key(r):
    return f"MOCK-{r.number:04}-{r.version}"


@router.post("/requirements/{rid}/jira")
def create(rid: UUID, body: Create, s: DB, m: Editor):
    check(body.confirm, "Explicit confirmation required", 422)
    check(s.get(Org, m.organization_id).jira_enabled, "Jira disabled")
    r = find(s, m, rid, body.revision)
    check(r.status in ("Approved", "Jira Failed"), "Approval required or issue already in progress", 409)
    v = current(s, r)
    p = preview(v, modes(s, m))
    remote = target(p)
    i = s.scalar(scoped(Issue, m).where(Issue.version_id == v.id))
    if i:
        check(i.status == "Jira Failed" and i.remote == remote, "Reconcile first", 409)
        i.attempts += 1
    else:
        i = Issue(
            organization_id=m.organization_id,
            version_id=v.id,
            mode=p["jira"],
            marker=p["marker"],
            remote=remote,
            attempts=1,
        )
        s.add(i)
    i.scenario = body.scenario if i.mode == "Mock" else "live"
    r.status = i.status = "Jira Creating"
    r.error = None
    event(s, m, r, i, "jira-submit")
    s.commit()
    if i.mode == "Mock":
        if body.scenario in ("timeout", "lost"):
            return finish(s, m, r, i, error="Mock · Timeout", unknown=True)
        if body.scenario != "success":
            return finish(s, m, r, i, error="Mock · " + body.scenario)
        return finish(s, m, r, i, key=mock_key(r))
    sent = False
    key = None
    error = None
    try:
        with client(p) as c:
            tid = validate(c, p["project_key"], p["issue_type"], p["priority"])
            sent = True
            response = c.post("issue", json=payload(p, tid))
            if response.status_code in (400, 401, 403, 404, 422, 429):
                sent = False
            response.raise_for_status()
            key = response.json()["key"]
            if not key:
                raise ValueError("Missing key")
    except HTTPException as exc:
        error = exc.detail
    except (httpx.HTTPError, KeyError, ValueError, TypeError):
        error = "Jira response uncertain" if sent else "Jira request failed"
    return finish(s, m, r, i, key, error, sent and not key)


@router.post("/requirements/{rid}/reconcile")
def reconcile(rid: UUID, body: Reconcile, s: DB, m: Editor):
    r = find(s, m, rid, body.revision)
    check(
        r.status == "Jira Unknown"
        or (r.status == "Jira Creating" and now() - r.updated_at > timedelta(minutes=5)),
        "No unresolved attempt or still in progress",
        409,
    )
    v = current(s, r)
    i = s.scalar(scoped(Issue, m).where(Issue.version_id == v.id))
    settings = modes(s, m)
    check(i and i.remote == target(settings), "Restore original Jira configuration first", 409)
    if i.mode == "Mock":
        keys = [mock_key(r)] if i.scenario in ("lost", "success") else []
    else:
        try:
            with client(settings) as c:
                jql = f'project = "{settings["project_key"]}" AND labels = "{i.marker}"'
                data = (
                    c.get("search/jql", params={"jql": jql, "fields": "key", "maxResults": 2})
                    .raise_for_status()
                    .json()
                )
                keys = [x["key"] for x in data["issues"]]
        except (httpx.HTTPError, KeyError, ValueError) as e:
            raise HTTPException(502, "Reconciliation unavailable") from e
    event(s, m, r, i, "reconcile")
    if len(keys) == 1:
        return finish(s, m, r, i, keys[0])
    if not keys and body.verified_absent:
        event(s, m, r, i, "verified-absent")
        return finish(s, m, r, i, error="Verified absent")
    return finish(
        s, m, r, i, error="Multiple results" if keys else "No match. Verify remotely.", unknown=True
    )
