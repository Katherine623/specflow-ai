import hashlib
import hmac
import json
import random
import re
from datetime import timedelta
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Request
from sqlalchemy import select
from starlette.concurrency import run_in_threadpool

from ..auth import DB, Actor, Admin, Editor, check, log
from ..db import DEMO, Issue, Org, Requirement, Session, Version, env, now
from ..requests import scoped
from . import providers as p
from .common import Body, Target, Text, add, get, public, version
from .models import Link, Repo, RepoSync
from .work import single_user_preview

router = APIRouter()
NAME = r"^[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9_][A-Za-z0-9_.-]{0,99}$"


def builtin(s, m):
    """可使用內建連線的工作區：展示帳號，或本機單人預覽的工作區（只在開發環境）。"""
    if DEMO and m.demo:
        return True
    return (
        single_user_preview()
        and s.scalar(select(Org.slug).where(Org.id == m.organization_id)) == "workspace"
    )


def refs(value):
    return set(
        re.findall(r"(?<![A-Z0-9])(?:MOCK-\d+-\d+|[A-Z][A-Z0-9_]*-\d+)(?![A-Z0-9])", value.upper())
    )


def suggest(s, repo):
    if repo.scope != "managed":
        return
    oid = repo.organization_id
    known = {}
    for v, n, key, latest in s.execute(
        select(Version.id, Requirement.number, Issue.key, Requirement.version == Version.number)
        .join(Requirement, Requirement.id == Version.requirement_id)
        .outerjoin(Issue, (Issue.version_id == Version.id) & (Issue.organization_id == oid))
        .where(Version.organization_id == oid, Requirement.organization_id == oid)
    ):
        if latest:
            known[f"REQ-{n:04}"] = known[f"REQ-{n}"] = v
        if key:
            known[key.upper()] = v
    existing = set(
        s.execute(
            select(Link.version_id, Link.pr, Link.sha).where(
                Link.repo_id == repo.id, Link.organization_id == oid
            )
        ).tuples()
    )
    messages = {x["sha"]: x["message"] for x in repo.data["commits"]}
    entries = [
        (
            x["number"],
            x["sha"],
            x["files"],
            " ".join(
                [
                    x["branch"],
                    x["title"],
                    x["description"],
                    *x.get("messages", []),
                    *(messages.get(sha, "") for sha in x["commits"]),
                ]
            ),
        )
        for x in repo.data["pulls"]
    ]
    seen = {x[1] for x in entries} | {sha for _, pr, sha in existing if pr}
    entries.extend((0, sha, [], msg) for sha, msg in messages.items() if sha not in seen)
    entries.extend((0, x["sha"], [], x["name"]) for x in repo.data["branches"] if x["sha"] not in seen)
    for pr, sha, files, description in entries:
        for ref in sorted(refs(description)):
            v = known.get(ref)
            if v and (v, pr, sha) not in existing:
                s.add(
                    Link(
                        organization_id=oid,
                        repo_id=repo.id,
                        version_id=v,
                        pr=pr,
                        sha=sha,
                        files=files,
                        state="Suggested",
                        reason=ref,
                    )
                )
                existing.add((v, pr, sha))


def update(s, repo, trigger="manual", scenario="normal", reference=None):
    if repo.retry and repo.retry > now():
        return False
    run = RepoSync(organization_id=repo.organization_id, repo_id=repo.id, trigger=trigger, outcome="ok")
    s.add(run)
    try:
        if repo.mode == "Live":
            if not p.allowed("GITHUB", s.get(Org, repo.organization_id).slug):
                raise p.Upstream("disabled")
            data = p.github_live(repo.name)
        else:
            old = repo.data
            if old and not reference:
                reference = old["pulls"][0]["title"].split()[0]
            data = p.github_mock(repo.name, reference, scenario, old)
    except (p.Upstream, ValueError, KeyError, IndexError, TypeError, AttributeError) as error:
        run.outcome = "failed"
        run.code = getattr(error, "code", "invalid_response")
        repo.failures += 1
        delay = max(
            getattr(error, "seconds", 0), min(900, 15 * 2 ** min(repo.failures - 1, 6))
        ) + random.randint(0, 4)
        repo.due = run.retry = now() + timedelta(seconds=delay)
        repo.retry = repo.due if run.code == "rate_limited" else None
        return False
    repo.data = data
    repo.synced = now()
    repo.retry = None
    repo.failures = 0
    repo.due = now() + timedelta(seconds=max(60, int(env("GITHUB_SYNC_SECONDS", "900"))))
    suggest(s, repo)
    return True


def due():
    with Session() as s:
        ids = s.scalars(
            select(Repo.id).where(Repo.due <= now(), Repo.enabled.is_(True)).order_by(Repo.due).limit(4)
        ).all()
    for rid in ids:
        with Session() as s:
            repo = s.scalar(
                select(Repo)
                .where(Repo.id == rid, Repo.enabled.is_(True), Repo.due <= now())
                .with_for_update(skip_locked=True)
            )
            if repo:
                update(s, repo, "retry" if repo.failures else "scheduled")
                s.commit()


class Create(Body):
    name: str
    mode: Literal["Live", "Mock"] = "Mock"
    scope: Literal["managed", "internal"] = "managed"
    reference: Text | None = None


def self_repo(name):
    return name.lower() in {"katherine623/specflow-ai", env("SELF_REPOSITORY", "").lower()}


@router.post("/repos")
def create(body: Create, s: DB, m: Editor):
    check(body.mode != "Mock" or m.demo or builtin(s, m), "Not available in this workspace")
    name = body.name.lower()
    check(re.fullmatch(NAME, name), "Invalid repository", 422)
    if body.mode == "Live":
        check(m.role == "Admin" and p.allowed("GITHUB", s.get(Org, m.organization_id).slug))
        check(
            not body.reference and name in env("GITHUB_REPOSITORIES", "").lower().split(","),
            "Repository not allowed",
            403,
        )
    repo = add(
        s, m, Repo, name=name, scope="internal" if self_repo(name) else body.scope, mode=body.mode
    )
    ok = update(s, repo, reference=body.reference)
    log(s, m, "repo-connect", repo=repo.id)
    s.commit()
    return {"id": repo.id, "ok": ok}


class Sync(Body):
    scenario: Literal["normal", "failure", "failed_ci", "fixed", "limited"] = "normal"


@router.post("/repos/{repo_id}/sync")
def sync(repo_id: UUID, body: Sync, s: DB, m: Editor):
    repo = get(s, m, Repo, repo_id, True)
    check(repo.enabled, "Disabled", 409)
    check(
        repo.mode == "Mock" or body.scenario == "normal",
        "Sync scenarios apply to built-in repositories only",
        422,
    )
    check(not repo.retry or repo.retry <= now(), "Retry later", 429)
    ok = update(s, repo, scenario=body.scenario)
    log(s, m, "repo-sync", repo=repo.id, success=ok)
    s.commit()
    return {"ok": ok}


@router.patch("/repos/{repo_id}")
def toggle(repo_id: UUID, enabled: bool, s: DB, m: Admin):
    repo = get(s, m, Repo, repo_id, True)
    repo.enabled = enabled
    log(s, m, "repo-enabled", repo=repo.id, enabled=enabled)
    s.commit()
    return {"enabled": enabled}


def summary(s, m):
    repos = s.scalars(scoped(Repo, m).order_by(Repo.created_at.desc())).all()
    history = s.scalars(scoped(RepoSync, m).order_by(RepoSync.created_at.desc()).limit(100))
    links = s.execute(
        select(Link, Version.number, Requirement.number, Requirement.id, Issue.key)
        .join(Version, Link.version_id == Version.id)
        .join(Requirement, Requirement.id == Version.requirement_id)
        .outerjoin(
            Issue, (Issue.version_id == Version.id) & (Issue.organization_id == m.organization_id)
        )
        .where(
            Link.organization_id == m.organization_id,
            Requirement.organization_id == m.organization_id,
            Version.organization_id == m.organization_id,
        )
        .order_by(Link.updated_at.desc())
    ).all()
    return {
        "repositories": [
            public(x, "name", "mode", "scope", "enabled", "synced", "due", "failures", "data")
            for x in repos
        ],
        "history": [public(x, "repo_id", "trigger", "outcome", "code", "retry") for x in history],
        "links": [
            dict(
                **public(x, "repo_id", "pr", "sha", "files", "state", "reason", "version_id"),
                version=v,
                number=n,
                requirement_id=rid,
                jira=key,
            )
            for x, v, n, rid, key in links
        ],
    }


@router.get("/repos")
def list_repos(s: DB, m: Actor):
    return summary(s, m)


class Connect(Target):
    repo_id: UUID
    pr: int = 0
    sha: str


@router.post("/links")
def connect(body: Connect, s: DB, m: Editor):
    r, v = version(s, m, body.requirement_id, body.version_id)
    repo = get(s, m, Repo, body.repo_id, True)
    check(repo.scope == "managed" and repo.enabled)
    pool = repo.data.get("pulls" if body.pr else "commits", [])
    item = next((x for x in pool if x["sha"] == body.sha and x.get("number", 0) == body.pr), None)
    check(item, "Not found", 404)
    existing = s.scalar(
        scoped(Link, m).where(
            Link.version_id == v.id, Link.repo_id == repo.id, Link.pr == body.pr, Link.sha == body.sha
        )
    )
    check(not existing or existing.state != "Confirmed", "Already confirmed", 409)
    link = existing or add(
        s,
        m,
        Link,
        version_id=v.id,
        repo_id=repo.id,
        pr=body.pr,
        sha=body.sha,
        files=item.get("files", []),
        state="Explicit",
        reason="manual",
    )
    link.state = "Explicit"
    link.actor_id = m.user_id
    log(s, m, "link-explicit", r, link=link.id, version=v.number)
    s.commit()
    return {"id": link.id}


@router.patch("/links/{link_id}")
def decide(link_id: UUID, state: Literal["Confirmed", "Rejected"], s: DB, m: Editor):
    link = get(s, m, Link, link_id, True)
    v = get(s, m, Version, link.version_id)
    r = get(s, m, Requirement, v.requirement_id, True)
    repo = get(s, m, Repo, link.repo_id)
    if state == "Confirmed":
        check(repo.scope == "managed" and repo.enabled)
        if link.pr:
            check(
                any(x["number"] == link.pr and x["sha"] == link.sha for x in repo.data["pulls"]),
                "Stale pull request",
                409,
            )
    link.state = state
    link.actor_id = m.user_id
    log(s, m, "link-" + state.lower(), r, link=link.id, version=v.number)
    s.commit()
    return {"state": state}


def receive(raw, signature, event, delivery):
    secret = p.credential("GITHUB_WEBHOOK_SECRET")
    check(secret, "Webhook disabled", 503)
    check(
        re.fullmatch("sha256=[a-f0-9]{64}", signature)
        and hmac.compare_digest(
            "sha256=" + hmac.digest(secret.encode(), raw, "sha256").hex(), signature
        ),
        "Invalid signature",
        401,
    )
    if event not in ["push", "pull_request", "workflow_run", "pull_request_review"]:
        return "ignored"
    try:
        name = json.loads(raw)["repository"]["full_name"].lower()
    except (ValueError, TypeError, KeyError, AttributeError, RecursionError):
        check(False, "Invalid payload", 400)
    with Session() as s:
        slug = env("GITHUB_WEBHOOK_ORG", "a") if DEMO else env("LIVE_ORG", "primary")
        mode = "Mock" if DEMO else "Live"
        repo = s.scalar(
            select(Repo)
            .join(Org)
            .where(Org.slug == slug, Repo.name == name, Repo.mode == mode, Repo.enabled.is_(True))
            .with_for_update(of=Repo)
        )
        if not repo or (not DEMO and not p.allowed("GITHUB", slug)):
            return "ignored"
        digest = hashlib.sha256(raw).hexdigest()
        identifier = hashlib.sha256(delivery.encode()).hexdigest() if delivery else digest
        if s.scalar(
            select(RepoSync.id).where(
                RepoSync.organization_id == repo.organization_id,
                (RepoSync.event_id == identifier) | (RepoSync.code == digest),
            )
        ):
            return "duplicate"
        s.add(
            RepoSync(
                organization_id=repo.organization_id,
                repo_id=repo.id,
                trigger="webhook",
                outcome="queued",
                event_id=identifier,
                code=digest,
            )
        )
        repo.due = max(now(), repo.retry or now())
        s.commit()
        return "queued"


@router.post("/github/webhook", status_code=202)
async def webhook(request: Request):
    body = bytearray()
    async for chunk in request.stream():
        check(len(body) + len(chunk) <= 1048576, "Payload too large", 413)
        body.extend(chunk)
    h = request.headers
    return {
        "result": await run_in_threadpool(
            receive,
            bytes(body),
            h.get("X-Hub-Signature-256", ""),
            h.get("X-GitHub-Event", ""),
            h.get("X-GitHub-Delivery", ""),
        )
    }
