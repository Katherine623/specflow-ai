"""GitHub App 安裝權杖由部署層輪替。所有整合讀取固定服務網域，不接收任意 URL。"""

import re
from datetime import timedelta
from pathlib import Path

import httpx

from ..db import DEMO, env, now
from .common import stamp, utc


class Upstream(Exception):
    def __init__(self, code="unavailable", seconds=0):
        self.code, self.seconds = code, seconds
        super().__init__(code)


def credential(key):
    file = env(key + "_FILE")
    if file:
        try:
            return Path(file).read_text().strip()
        except OSError:
            return ""
    return env(key, "")


def allowed(provider, slug):
    from .. import delivery_bridge

    if delivery_bridge.workspace(slug):
        return (
            provider in {"GITHUB", "CONFLUENCE", "SALESFORCE"}
            and env(provider + "_READ_ENABLED") == "true"
        )

    return (
        not DEMO
        and slug == env("LIVE_ORG", "primary")
        and env(provider + "_READ_ENABLED", "false").lower() == "true"
    )


def session(url, token):
    from .. import delivery_bridge

    if delivery_bridge.enabled():
        if url == env("SALESFORCE_URL"):
            return delivery_bridge.session("salesforce", url)
        if (
            url
            == "https://api.atlassian.com/ex/confluence/"
            + env("CONFLUENCE_CLOUD_ID", "")
            + "/wiki/api/v2/"
        ):
            return delivery_bridge.session("confluence", url)
        raise Upstream("denied")

    if not token:
        raise Upstream("not_configured")
    return httpx.Client(
        base_url=url, headers={"Authorization": "Bearer " + token}, timeout=10, follow_redirects=False
    )


def read(c, path, params=None, raw=False):
    try:
        with c.stream("GET", path, params=params) as r:
            if r.status_code != 200:
                delay = r.headers.get("Retry-After", "")
                if r.status_code == 429 or r.headers.get("X-RateLimit-Remaining") == "0":
                    reset = r.headers.get("X-RateLimit-Reset", "")
                    wait = int(delay) if re.fullmatch(r"\d{1,8}", delay) else 60
                    if reset.isdigit() and len(reset) < 12:
                        from time import time

                        wait = max(wait, int(reset) - int(time()) + 1)
                    raise Upstream("rate_limited", min(wait, 86400))
                raise Upstream("denied" if r.status_code in (401, 403, 404) else "unavailable")
            buf = bytearray()
            for part in r.iter_bytes(65536):
                if len(buf) + len(part) > 5000000:
                    raise Upstream("oversize")
                buf.extend(part)
            if raw:
                return bytes(buf).decode("utf-8-sig")
            import json

            return json.loads(buf)
    except (httpx.HTTPError, ValueError, RecursionError):
        raise Upstream() from None


def clean(value):
    x = str(value or "")[:3000]
    return re.sub(
        r"(?i)(?:gh[pousr]_|github_pat_|sk-proj-)[\w-]+|(?:bearer\s+|(?:token|secret|password|api[_-]?key)\s*[:=]\s*)[^\s,]+",
        "[redacted]",
        x,
    ).replace("\x00", "")


def reviews(entries):
    states = {}
    for item in entries:
        state = item["state"]
        if state != "COMMENTED":
            states[item["user"]["login"]] = state
    return (
        "changes_requested"
        if "CHANGES_REQUESTED" in states.values()
        else "approved"
        if "APPROVED" in states.values()
        else "pending"
    )


def duration(start, end):
    return max(0, int((utc(end) - utc(start)).total_seconds())) if start and end else None


def failure(jobs):
    bad = " ".join(x["name"] for x in jobs if x["result"] in ("failure", "timed_out")).lower()
    return next((k for k in ("test", "build", "lint", "deploy", "security") if k in bad), "other")


def github_live(name):
    from .. import delivery_bridge

    if delivery_bridge.enabled():
        if not name or name != env("GITHUB_REPOSITORIES"):
            raise Upstream("denied")
        try:
            return delivery_bridge.invoke("github", {"repo": name})["data"]
        except (httpx.HTTPError, KeyError):
            raise Upstream() from None

    if name not in env("GITHUB_REPOSITORIES", "").lower().split(","):
        raise Upstream("not_configured")
    with session(
        "https://api.github.com/repos/" + name + "/", credential("GITHUB_INSTALLATION_TOKEN")
    ) as c:
        c.headers["Accept"] = "application/vnd.github+json"
        # GitHub rejects a trailing slash on the repository metadata endpoint.
        repo = read(c, str(c.base_url).rstrip("/"))
        if repo["full_name"].lower() != name:
            raise Upstream("repository_mismatch")
        branches = [
            {"name": x["name"], "sha": x["commit"]["sha"], "protected": x["protected"]}
            for x in read(c, "branches", {"per_page": 100})
        ]
        commits = [
            {
                "sha": x["sha"],
                "message": clean(x["commit"]["message"]),
                "author": (x.get("author") or {}).get("login"),
                "at": x["commit"]["author"]["date"],
            }
            for x in read(c, "commits", {"per_page": 50})
        ]
        contributors = [
            {"login": x["login"], "count": x["contributions"]}
            for x in read(c, "contributors", {"per_page": 100})
        ]
        pulls = []
        for p in read(
            c, "pulls", {"state": "all", "sort": "updated", "direction": "desc", "per_page": 12}
        ):
            path = "pulls/" + str(int(p["number"]))
            info = read(c, path)
            files = read(c, path + "/files", {"per_page": 100})
            review = read(c, path + "/reviews", {"per_page": 100})
            pr_commits = read(c, path + "/commits", {"per_page": 100})
            shas = [x["sha"] for x in pr_commits]
            pulls.append(
                {
                    "number": p["number"],
                    "title": clean(info["title"]),
                    "description": clean(info.get("body")),
                    "branch": info["head"]["ref"],
                    "sha": info["head"]["sha"],
                    "commits": shas,
                    "messages": [clean(x.get("commit", {}).get("message")) for x in pr_commits],
                    "author": info["user"]["login"],
                    "state": info["state"],
                    "merged": bool(info["merged"]),
                    "review": reviews(review),
                    "created": info["created_at"],
                    "updated": info["updated_at"],
                    "reviewed": next((x["submitted_at"] for x in review if x.get("submitted_at")), None),
                    "files": [clean(x["filename"]) for x in files],
                    "file_count": info["changed_files"],
                }
            )
        runs = []
        for run in read(c, "actions/runs", {"per_page": 12})["workflow_runs"]:
            path = "actions/runs/" + str(int(run["id"]))
            job_page = read(c, path + "/jobs", {"per_page": 100})
            jobs = [
                {
                    "name": clean(x["name"]),
                    "result": x.get("conclusion") or x["status"],
                    "duration": duration(x.get("started_at"), x.get("completed_at")),
                }
                for x in job_page["jobs"]
            ]
            artifacts = [
                {"name": clean(x["name"]), "size": x["size_in_bytes"], "expired": x["expired"]}
                for x in read(c, path + "/artifacts")["artifacts"]
            ]
            runs.append(
                {
                    "id": run["id"],
                    "workflow_id": run.get("workflow_id"),
                    "name": clean(run["name"]),
                    "sha": run["head_sha"],
                    "pr": [x["number"] for x in run["pull_requests"]],
                    "attempt": run["run_attempt"],
                    "status": run["status"],
                    "result": run["conclusion"],
                    "started": run.get("run_started_at") or run["created_at"],
                    "duration": duration(run.get("run_started_at"), run["updated_at"])
                    if run["status"] == "completed"
                    else None,
                    "jobs": jobs,
                    "partial_jobs": job_page.get("total_count") != len(jobs),
                    "artifacts": artifacts,
                    "failure": failure(jobs) if run["conclusion"] == "failure" else None,
                }
            )
        return {
            "default_branch": repo["default_branch"],
            "private": repo["private"],
            "description": clean(repo.get("description")),
            "branches": branches,
            "commits": commits,
            "contributors": contributors,
            "pulls": pulls,
            "runs": runs,
        }


def github_mock(name, reference, scenario="normal", previous=None):
    import hashlib

    if scenario == "failure":
        raise Upstream()
    if scenario == "limited":
        raise Upstream("rate_limited", 30)
    if previous and scenario == "normal":
        return previous
    fixed = scenario == "fixed"
    fail = scenario == "failed_ci"
    ref = reference or "SPEC-87"
    at = stamp()
    before = (now() - timedelta(days=10)).isoformat() + "Z"
    sha = hashlib.sha1((name + ref + str(fixed)).encode(), usedforsecurity=False).hexdigest()
    branch = "feature/" + ref.lower() + "-delegation"
    pr = {
        "number": 42,
        "title": ref + " · Delegate access",
        "description": ref + " · Verify access expiry",
        "author": "eric-huang",
        "branch": branch,
        "sha": sha,
        "commits": [sha],
        "state": "closed" if fixed else "open",
        "merged": fixed,
        "created": before,
        "updated": at if fixed else before,
        "review": "approved" if fixed else "pending",
        "reviewed": at if fixed else None,
        "files": ["web/Delegate.vue", "api/reports.py", "db/roles.sql", "tests/test_expiry.py"],
        "file_count": 4,
    }
    result = "failure" if fail else "success"
    runs = [
        {
            "id": 202 if fixed else 201,
            "name": "Managed project CI",
            "sha": sha,
            "attempt": 1,
            "pr": [42],
            "status": "completed",
            "result": result,
            "started": at,
            "duration": 102 if fixed else 146,
            "jobs": [
                {"name": "build", "result": "success", "duration": 48},
                {"name": "test", "result": result, "duration": 54 if fixed else 98},
            ],
            "artifacts": [{"name": "junit.xml", "size": 1824, "expired": False}],
            "failure": "test" if fail else None,
        }
    ]
    commits = [
        {
            "sha": sha,
            "message": ref + " · " + ("Fix expiry" if fixed else "Delegate reports"),
            "author": "eric-huang",
            "at": at,
        }
    ]
    if previous and previous["commits"][0]["sha"] != sha:
        commits += previous["commits"]
        runs += previous["runs"]
    return {
        "default_branch": "main",
        "private": True,
        "description": "權限與報表服務 · " + name,
        "contributors": [{"login": "eric-huang", "count": len(commits)}],
        "branches": [
            {"name": branch, "sha": sha, "protected": False},
            {"name": "main", "sha": sha, "protected": True},
        ],
        "commits": commits,
        "pulls": [pr],
        "runs": runs,
    }
