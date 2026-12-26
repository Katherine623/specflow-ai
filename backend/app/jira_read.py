"""Jira Cloud 唯讀介面與本機工單資料。只取交付必要欄位。"""

import re
from datetime import UTC, date, datetime, timedelta
from typing import Literal
from zoneinfo import ZoneInfo

import httpx
from fastapi import HTTPException
from pydantic import AwareDatetime, BaseModel, ValidationError

from . import jira_client as jira
from .db import DEMO, env, now

FIELDS = "project,summary,status,assignee,priority,duedate,updated,resolution"
Scenario = Literal[
    "normal",
    "delayed",
    "blocked",
    "testing",
    "done",
    "failure",
    "duplicate",
    "out_of_order",
    "rate_limit",
    "reopened",
]
STATES = {
    "normal": ("In Progress", "indeterminate", "In Progress", 6),
    "delayed": ("In Progress", "indeterminate", "In Progress", -4),
    "blocked": ("Blocked", "indeterminate", "In Progress", 2),
    "testing": ("Ready for QA", "indeterminate", "In Progress", 1),
    "done": ("Done", "done", "Done", -2),
    "reopened": ("Reopened", "new", "To Do", 4),
}


def today():
    return datetime.now(ZoneInfo(env("JIRA_TIMEZONE", "Asia/Taipei"))).date()


def stage_for(status, key):
    name = status.casefold().strip()
    if key == "done":
        return "done"
    testing = env(
        "JIRA_TEST_STATUSES", "Ready for QA,In QA,Testing,In Testing,Ready for Test,待測試,測試中"
    )
    blocked = env("JIRA_BLOCKED_STATUSES", "Blocked,On Hold,受阻,已阻擋")
    if name in {x.strip().casefold() for x in testing.split(",")}:
        return "testing"
    if name in {x.strip().casefold() for x in blocked.split(",")}:
        return "blocked"
    return "progress" if key == "indeterminate" else "todo"


class ReadFailure(Exception):
    def __init__(self, code, retry=False, delay=0):
        self.code = code
        self.retry = retry
        self.delay = delay
        super().__init__(code)


class Name(BaseModel):
    name: str


class Category(Name):
    key: str


class Status(Name):
    statusCategory: Category


class Assignee(BaseModel):
    displayName: str


class Project(BaseModel):
    key: str


class Fields(BaseModel):
    project: Project
    summary: str
    status: Status
    updated: AwareDatetime
    assignee: Assignee | None = None
    priority: Name | None = None
    duedate: date | None = None
    resolution: Name | None = None


class RemoteIssue(BaseModel):
    key: str
    fields: Fields


def live_settings(org):
    from . import delivery_bridge

    if (
        (DEMO and not delivery_bridge.workspace(org.slug))
        or org.slug != env("LIVE_ORG", "primary")
        or env("JIRA_MODE") != "live"
        or env("JIRA_READ_ENABLED", "false").lower() != "true"
    ):
        raise ReadFailure("live_disabled")
    if not jira.configured():
        raise ReadFailure("config_missing")
    settings = {"jira": "Live", "project_key": env("JIRA_PROJECT_KEY")}
    try:
        jira.target(settings)
    except HTTPException as exc:
        raise ReadFailure("config_invalid") from exc
    return settings


def check_response(response):
    code = response.status_code
    if code == 200:
        return
    after = response.headers.get("Retry-After", "")
    delay = int(after) if re.fullmatch(r"[0-9]{1,9}", after) else 0
    if code == 429:
        raise ReadFailure("rate_limited", bool(delay), delay)
    if 500 <= code < 600 or code == 408:
        raise ReadFailure("upstream", True, delay)
    raise ReadFailure(
        {401: "unauthorized", 403: "forbidden", 404: "not_found"}.get(code, "request_rejected")
    )


def read_live(org, issue, probe=False):
    settings = live_settings(org)
    project = settings["project_key"]
    if issue.remote != jira.target(settings) or not re.fullmatch(
        re.escape(project) + r"-[1-9]\d*", issue.key
    ):
        raise ReadFailure("project_mismatch")
    try:
        with jira.client(settings) as c:
            if probe:
                check_response(c.get("myself"))
                check_response(c.get("project/" + project))
                perms = c.get(
                    "mypermissions", params={"permissions": "BROWSE_PROJECTS", "projectKey": project}
                )
                check_response(perms)
                if not perms.json()["permissions"]["BROWSE_PROJECTS"]["havePermission"]:
                    raise ReadFailure("forbidden")
            response = c.get("issue/" + issue.key, params={"fields": FIELDS})
            check_response(response)
            remote = RemoteIssue.model_validate(response.json())
    except HTTPException as exc:
        # jira.client() 以 HTTPException 回報 API 位址等設定錯誤；背景同步需轉為固定代號。
        raise ReadFailure("config_invalid") from exc
    except httpx.HTTPError as exc:
        raise ReadFailure("network", True) from exc
    except (ValidationError, ValueError, TypeError, KeyError) as exc:
        raise ReadFailure("invalid_response") from exc
    f = remote.fields
    if f.project.key != project or remote.key != issue.key:
        raise ReadFailure("project_mismatch")
    cat = f.status.statusCategory
    return {
        "key": remote.key,
        "summary": f.summary,
        "status": f.status.name,
        "category": cat.name,
        "category_key": cat.key,
        "assignee": f.assignee.displayName if f.assignee else None,
        "priority": f.priority.name if f.priority else None,
        "due_date": f.duedate,
        "remote_updated_at": f.updated.astimezone(UTC).replace(tzinfo=None),
        "resolution": f.resolution.name if f.resolution else None,
        "url": issue.remote.rsplit("/", 1)[0] + "/browse/" + remote.key,
    }


def read_mock(issue, version, d, scenario=None):
    if scenario == "failure":
        raise ReadFailure("network", True)
    if scenario == "rate_limit":
        raise ReadFailure("rate_limited", True, 30)
    if not scenario and d.remote_updated_at:
        return {
            key: getattr(d, key)
            for key in (
                "key",
                "summary",
                "status",
                "category",
                "category_key",
                "assignee",
                "priority",
                "due_date",
                "remote_updated_at",
                "resolution",
                "url",
            )
        }
    n = int(issue.key.split("-")[1])
    default = (
        "normal",
        "testing",
        "delayed",
        "done",
        "blocked",
        "normal",
        "done",
        "normal",
        "reopened",
    )[n % 9]
    status, cat, name, days = STATES[scenario or default]
    return {
        "key": issue.key,
        "summary": version.result["jira"]["summary"],
        "status": status,
        "category": name,
        "category_key": cat,
        "assignee": ("Jamie Lin", "Morgan Wu", "Evan Chen", "Iris Lee")[n % 4],
        "priority": jira.PRIORITY[version.result["priority"]["value"]],
        "due_date": today() + timedelta(days=days),
        "remote_updated_at": max(now(), d.remote_updated_at + timedelta(milliseconds=1))
        if d.remote_updated_at
        else now(),
        "resolution": "Done" if cat == "done" else None,
        "url": f"/requirements/{version.requirement_id}?tab=delivery&issue={issue.id}",
    }
