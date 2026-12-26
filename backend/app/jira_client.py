import re

import httpx

from .auth import check
from .db import env


def oauth_enabled():
    return env("JIRA_AUTH_MODE", "basic") == "oauth"


def configured():
    if not env("JIRA_BASE_URL") or not env("JIRA_PROJECT_KEY"):
        return False
    if oauth_enabled():
        # 保留 Live 路由，使未授權或過期時明確失敗，不改在工作區內建立議題。
        return True
    return env("JIRA_AUTH_MODE", "basic") == "basic" and bool(
        env("JIRA_EMAIL") and env("JIRA_API_TOKEN")
    )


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
    from . import delivery_bridge

    if delivery_bridge.enabled():
        if (
            settings["jira"] != "Live"
            or settings["project_key"] != env("JIRA_PROJECT_KEY")
            or not re.fullmatch(
                r"https://api\.atlassian\.com/ex/jira/[a-f0-9-]{36}", env("JIRA_API_ORIGIN", "")
            )
        ):
            raise httpx.RequestError("Invalid project")
        return delivery_bridge.session("jira", env("JIRA_API_ORIGIN") + "/rest/api/3/")

    base = target(settings).rsplit("/", 1)[0]
    if oauth_enabled():
        from .jira_oauth import AuthProblem, JiraAuth, binding

        try:
            who = binding()
        except AuthProblem:
            raise httpx.RequestError("Invalid Jira OAuth configuration") from None
        if settings["project_key"] != who["key"] or base != who["base"]:
            raise httpx.RequestError("Jira project mismatch")
        origin = who["url"]
        auth = JiraAuth()
    else:
        origin = env("JIRA_API_ORIGIN") or base
        auth = (env("JIRA_EMAIL"), env("JIRA_API_TOKEN"))
    check(
        settings["jira"] == "Live"
        and (
            origin == base
            or re.fullmatch(
                r"https://api\.atlassian\.com/ex/jira/[a-fA-F0-9]{8}(?:-[a-fA-F0-9]{4}){3}-[a-fA-F0-9]{12}",
                origin,
            )
        ),
        "Invalid Jira API origin",
        422,
    )
    return httpx.Client(
        base_url=origin + "/rest/api/3/",
        trust_env=False,
        follow_redirects=False,
        auth=auth,
        timeout=12,
    )


PRIORITY = {
    "Must Have": "High",
    "Should Have": "Medium",
    "Could Have": "Low",
    "Won't Have This Release": "Lowest",
}
