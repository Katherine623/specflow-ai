import re

import httpx

from .auth import check
from .db import env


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


PRIORITY = {
    "Must Have": "High",
    "Should Have": "Medium",
    "Could Have": "Low",
    "Won't Have This Release": "Lowest",
}
