from collections import Counter
from datetime import date, timedelta
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Query
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy import and_, case, func, or_, select

from .auth import DB, Actor, Editor, check, log, profile
from .db import (
    DEMO,
    Analysis,
    Approval,
    Audit,
    Criterion,
    Customer,
    Feedback,
    Functional,
    Issue,
    Org,
    Project,
    Question,
    Risk,
    User,
    Version,
    env,
    now,
)
from .db import Requirement as R
from .delivery_query import Filter, filtered, projection, serialize

router = APIRouter()
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: Text
    customer: Text
    project: Text
    original: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=30000)]
    source: Literal["Email", "Meeting", "Customer Feedback", "Internal Request", "Support Ticket"]
    delivery: date | None = None


class Rev(BaseModel):
    revision: int


class EditInput(Input, Rev):
    pass


def modes(s, m):
    from . import delivery_bridge, jira_client, nova

    org = s.get(Org, m.organization_id)
    allowed = not m.demo and org.slug == env("LIVE_ORG", "primary") and not DEMO
    mode = env("AI_MODE", "mock").lower()
    if DEMO and mode == "mock" and nova.enabled(org, m):
        ai = "Bedrock"
    elif mode == "mock":
        ai = "Mock"
    elif allowed and mode == "ollama":
        from .ollama import enabled

        ai = "Ollama" if enabled() else "Disabled"
    elif allowed and mode == "openai" and env("OPENAI_API_KEY") and env("OPENAI_MODEL"):
        ai = "OpenAI"
    elif allowed and mode == "bedrock" and env("BEDROCK_MODEL_ID"):
        ai = "Bedrock"
    else:
        ai = "Disabled"
    jira = (
        "Live"
        if (allowed or delivery_bridge.owner(org.slug, m))
        and env("JIRA_MODE") == "live"
        and jira_client.configured()
        else "Mock"
    )
    return {"ai": ai, "jira": jira, "project_key": env("JIRA_PROJECT_KEY") if jira == "Live" else "DEMO"}


@router.get("/me")
def me(s: DB, m: Actor):
    from .rc.sources import settings as providers

    settings = modes(s, m)
    return {
        **profile(s, m),
        **settings,
        "owner_bedrock": settings["ai"] == "Bedrock" and env("APP_ENV") == "private_demo",
        "providers": {key: info["mode"] == "Live" for key, info in providers(s, m).items()},
        "jira_enabled": (m.demo or settings["jira"] == "Live")
        and s.get(Org, m.organization_id).jira_enabled,
        "copilot_model": settings["ai"] == "OpenAI" and env("COPILOT_MODEL_ENABLED") == "true",
        "jira_read_enabled": settings["jira"] == "Live"
        and env("JIRA_READ_ENABLED", "false").lower() == "true",
    }


def scoped(model, m):
    return select(model).where(model.organization_id == m.organization_id)


def find(s, m, rid, revision=None):
    q = scoped(R, m).where(R.id == str(rid))
    if revision is not None:
        q = q.with_for_update()
    r = s.scalar(q.execution_options(populate_existing=True))
    check(r, "Not found", 404)
    check(revision is None or revision == r.revision, "Conflict. Please refresh.", 409)
    return r


def editable(r):
    check(
        r.status not in ["Analyzing", "Jira Unknown", "Jira Creating"],
        "Resolve pending operation first",
        409,
    )


def current(s, r):
    return s.scalar(
        select(Version).where(
            Version.requirement_id == r.id,
            Version.number == r.version,
            Version.organization_id == r.organization_id,
        )
    )


def bind(s, m, r, data):
    for model, key in [(Customer, "customer"), (Project, "project")]:
        obj = s.scalar(scoped(model, m).where(model.name == data[key]))
        if not obj:
            obj = model(organization_id=m.organization_id, name=data[key])
            s.add(obj)
            s.flush()
        setattr(r, key + "_id", obj.id)
    for key in ("title", "original", "source", "delivery"):
        setattr(r, key, data[key])


def snapshot(s, r):
    return {
        "title": r.title,
        "source": r.source,
        "delivery": r.delivery.isoformat() if r.delivery else None,
        "original": r.original,
        "customer": s.get(Customer, r.customer_id).name,
        "project": s.get(Project, r.project_id).name,
    }


def record(s, m, r, action, result=None, analysis=None, at=None):
    oid = m.organization_id
    at = at or now()
    r.updated_at = at
    if action != "create":
        r.version += 1
    r.error = None
    v = Version(
        organization_id=oid,
        requirement_id=r.id,
        number=r.version,
        editor_id=m.user_id,
        action=action,
        analysis_id=analysis,
        snapshot=snapshot(s, r),
        result=result,
        created_at=at,
        updated_at=at,
    )
    s.add(v)
    s.flush()
    if result:
        refs = {}
        for f in result["functional"]:
            item = Functional(
                organization_id=oid,
                version_id=v.id,
                code=f["id"],
                content=f["content"],
                source_reference=f["source_reference"],
            )
            s.add(item)
            refs[f["id"]] = item
        s.flush()
        for a in result["criteria"]:
            s.add(
                Criterion(
                    organization_id=oid,
                    functional_id=refs[a["fr_id"]].id,
                    content=a["content"],
                    category=a["category"],
                )
            )
        for q in result["questions"]:
            s.add(
                Question(
                    organization_id=oid,
                    version_id=v.id,
                    code=q["id"],
                    content=q["content"],
                    priority=q["priority"],
                    answer=q["answer"],
                )
            )
        for risk in result["risks"]:
            s.add(Risk(organization_id=oid, version_id=v.id, data=risk))
    log(s, m, action, r, version=r.version)
    return v


def info(s, m, r):
    v = current(s, r)
    ai = s.get(Analysis, v.analysis_id) if v.analysis_id else None
    issue = s.scalar(scoped(Issue, m).where(Issue.version_id == v.id))
    versions = s.execute(
        select(Version.number, Version.action, Version.created_at)
        .where(Version.requirement_id == r.id)
        .order_by(Version.number.desc())
    )
    comments = s.execute(
        select(Feedback.content, User.name, Feedback.created_at)
        .join(User)
        .where(Feedback.requirement_id == r.id, Feedback.organization_id == m.organization_id)
        .order_by(Feedback.created_at)
    )
    events = s.execute(
        select(Audit.action, User.name, Audit.created_at, Audit.details)
        .join(User)
        .where(Audit.requirement_id == r.id, Audit.organization_id == m.organization_id)
        .order_by(Audit.created_at.desc())
    )
    return {
        "id": r.id,
        "number": r.number,
        "revision": r.revision,
        "version": r.version,
        "status": r.status,
        "priority": r.priority,
        "error": r.error,
        "owner": s.get(User, r.owner_id).name,
        "input": v.snapshot,
        "result": v.result,
        "issue": issue,
        "ai": ai,
        "history": [dict(x._mapping) for x in versions],
        "feedback": [dict(x._mapping) for x in comments],
        "events": [dict(x._mapping) for x in events],
    }


def insert(s, m, body, at=None):
    org = s.scalar(select(Org).where(Org.id == m.organization_id).with_for_update())
    org.counter += 1
    r = R(organization_id=org.id, number=org.counter, owner_id=m.user_id, created_at=at or now())
    bind(s, m, r, body.model_dump())
    s.add(r)
    s.flush()
    record(s, m, r, "create", at=at)
    return r


@router.post("/requirements", status_code=201)
def create(body: Input, s: DB, m: Editor):
    r = insert(s, m, body)
    s.commit()
    return info(s, m, r)


@router.get("/requirements/{rid}")
def detail(rid: UUID, s: DB, m: Actor):
    return info(s, m, find(s, m, rid))


@router.get("/requirements/{rid}/versions/{number}")
def version(rid: UUID, number: int, s: DB, m: Actor):
    r = find(s, m, rid)
    v = s.scalar(scoped(Version, m).where(Version.requirement_id == r.id, Version.number == number))
    check(v, "Not found", 404)
    return {
        "input": v.snapshot,
        "result": v.result,
        "ai": s.get(Analysis, v.analysis_id) if v.analysis_id else None,
        "issue": s.scalar(scoped(Issue, m).where(Issue.version_id == v.id)),
        "version": number,
    }


@router.put("/requirements/{rid}")
def update(rid: UUID, body: EditInput, s: DB, m: Editor):
    r = find(s, m, rid, body.revision)
    editable(r)
    bind(s, m, r, body.model_dump())
    r.status = "Draft"
    r.priority = "Unassigned"
    record(s, m, r, "revise")
    s.commit()
    return info(s, m, r)


class Comment(BaseModel):
    content: str = Field(min_length=1, max_length=4000, pattern=r"\S")


@router.post("/requirements/{rid}/feedback")
def comment(rid: UUID, body: Comment, s: DB, m: Actor):
    check(m.role != "Viewer")
    r = find(s, m, rid)
    s.add(
        Feedback(
            organization_id=m.organization_id,
            requirement_id=r.id,
            user_id=m.user_id,
            content=body.content,
        )
    )
    log(s, m, "feedback", r)
    s.commit()
    return info(s, m, r)


@router.get("/requirements")
def listing(
    s: DB,
    m: Actor,
    q: str = "",
    status: str = "",
    priority: str = "",
    delivery: Filter = "all",
    brief: bool = False,
    sort: str = "updated_at",
    desc: bool = True,
    page: int = Query(1, ge=1),
    size: int = Query(8, ge=1, le=100),
):
    cols = {
        "id": R.id,
        "number": R.number,
        "title": R.title,
        "customer": Customer.name,
        "priority": R.priority,
        "status": R.status,
        "owner": User.name,
        "created_at": R.created_at,
        "updated_at": R.updated_at,
    }
    p = projection(m.organization_id)
    cols["delivery"] = R.delivery
    cols["version"] = R.version
    cols.update({c.key: c for c in p.c if c.key not in ("rank", "rid")})
    query = (
        select(*(c.label(k) for k, c in cols.items()))
        .select_from(R)
        .join(User, User.id == R.owner_id)
        .join(
            Customer, and_(Customer.id == R.customer_id, Customer.organization_id == m.organization_id)
        )
        .outerjoin(p, and_(p.c.rid == R.id, p.c.rank == 1))
        .where(R.organization_id == m.organization_id)
    )
    query = filtered(query, p.c, delivery)
    if q.strip():
        word = "%" + q.strip() + "%"
        query = query.where(
            or_(
                R.title.ilike(word),
                p.c.jira_key.ilike(word),
                p.c.assignee.ilike(word),
                p.c.jira_summary.ilike(word),
                Customer.name.ilike(word),
                User.name.ilike(word),
                R.number == int(q.upper().removeprefix("REQ-"))
                if q.upper().removeprefix("REQ-").isdecimal() and len(q) < 14
                else False,
            )
        )
    if status:
        query = query.where(R.status == status)
    if priority:
        query = query.where(R.priority == priority)
    count = s.scalar(select(func.count()).select_from(query.subquery()))
    cols["risk"] = p.c.risk_score
    cols["overdue_days"] = case((p.c.late.is_(True), p.c.due_date))
    if sort == "overdue_days":
        desc = not desc
    col = cols.get(sort, R.updated_at)
    rows = s.execute(
        query.order_by((col.desc() if desc else col).nulls_last(), R.number.desc())
        .limit(size)
        .offset((page - 1) * size)
    )
    items = [serialize(x) for x in rows]
    if brief and items:
        summaries = s.execute(
            select(R.id, R.original, Version.result)
            .join(
                Version,
                (Version.requirement_id == R.id)
                & (Version.number == R.version)
                & (Version.organization_id == m.organization_id),
            )
            .where(R.organization_id == m.organization_id, R.id.in_([x["id"] for x in items]))
        )
        source = {rid: (text, answer or {}) for rid, text, answer in summaries}
        for x in items:
            text, answer = source.get(x["id"], ("", {}))
            x["brief"] = {
                "goal": (answer.get("summary", {}).get("content") or text)[:180],
                "question": next(
                    (v["content"][:160] for v in answer.get("questions", []) if not v.get("answer")),
                    None,
                ),
                "risk": next((v["content"][:160] for v in answer.get("risks", [])), None),
                "acceptance": next((v["content"][:200] for v in answer.get("criteria", [])), None),
                "analyzed": bool(answer),
            }
    return {"total": count, "items": items}


@router.get("/dashboard")
def dashboard(s: DB, m: Actor):
    today = now().date()
    series = [today - timedelta(days=i) for i in reversed(range(30))]
    rows = s.execute(
        select(R.status, R.priority, R.created_at).where(R.organization_id == m.organization_id)
    ).all()
    statuses = Counter(x.status for x in rows)
    priorities = Counter(x.priority for x in rows)
    decisions = s.scalars(scoped(Approval, m).where(Approval.decision == "Approved")).all()
    issues = s.scalars(scoped(Issue, m).where(Issue.status == "Jira Created")).all()

    def trend(dates):
        counts = Counter(x.date() for x in dates)
        return [counts[d] for d in series]

    edited = sum(x.edited for x in decisions)
    return {
        "total": len(rows),
        "pending": statuses["Draft"] + statuses["Analyzing"],
        "review": statuses["Pending Review"],
        "approved": sum(n for k, n in statuses.items() if k == "Approved" or k.startswith("Jira ")),
        "jira": len(issues),
        "hours": round(sum(x.review_seconds for x in decisions) / len(decisions) / 3600, 1)
        if decisions
        else None,
        "adoption": round(100 * (1 - edited / len(decisions)), 1) if decisions else None,
        "edits": [len(decisions) - edited, edited],
        "statuses": statuses,
        "priorities": priorities,
        "dates": series,
        "incoming": trend(x.created_at for x in rows),
        "completed": trend(x.created_at for x in decisions),
        "sparks": [
            trend(x.created_at for x in rows if x.status in group)
            for group in (["Draft", "Analyzing"], ["Pending Review"])
        ],
        "delivered": trend(x.created_at for x in issues),
    }
