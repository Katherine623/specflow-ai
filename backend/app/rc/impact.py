"""本機靜態擷取與版本差異。模型不能構造缺失的 API、表名或工時。"""

import ast
import difflib
import json
import re
from uuid import UUID

from fastapi import APIRouter
from sqlalchemy import select

from ..auth import DB, Actor, Editor, check, log
from ..db import Issue, Requirement, User, Version
from ..requests import scoped
from .common import Target, add, req_url, version
from .knowledge import permitted, search, similar
from .models import Assessment, Case, Link, Plan

router = APIRouter()


def static(kind, content):
    entries = []

    def put(d, x):
        if x:
            entries.append((d, str(x)[:180]))

    if kind == "Code":
        try:
            tree = ast.parse(content)
            for x in ast.walk(tree):
                if isinstance(x, ast.ImportFrom):
                    put("Dependency", x.module)
                if isinstance(x, ast.Import):
                    for n in x.names:
                        put("Dependency", n.name)
                if isinstance(x, ast.Assign) and any(
                    getattr(y, "id", None) == "__tablename__" for y in x.targets
                ):
                    put("Database", getattr(x.value, "value", None))
                if (
                    isinstance(x, ast.Call)
                    and getattr(x.func, "attr", "") in ("get", "post", "put", "patch", "delete")
                    and x.args
                ):
                    arg = getattr(x.args[0], "value", None)
                    if isinstance(arg, str) and arg.startswith("/"):
                        put("API", arg)
        except (SyntaxError, ValueError, RecursionError):
            pass
    if kind == "OpenAPI":
        try:
            doc = json.loads(content)
            for path, methods in doc["paths"].items():
                for method in methods:
                    if method in ("get", "post", "put", "patch", "delete"):
                        put("API", method.upper() + " " + path)
        except (KeyError, ValueError, AttributeError, TypeError, RecursionError):
            pass
    if kind in ("SQL", "Diff"):
        for x in re.findall(r"\b(?:create|alter|drop)\s+table\s+([\w.]+)", content, re.IGNORECASE):
            put("Database", x)
    if kind == "Diff":
        for path in re.findall(r"^(?:\+\+\+ b/|--- a/)([^\n]+)", content, re.MULTILINE):
            put(area(path), path)
    return entries[:100]


def area(path):
    x = path.lower()
    if "test" in x:
        return "Testing"
    if x.endswith((".vue", ".css", ".jsx", ".tsx")):
        return "Frontend"
    if x.endswith(".sql") or "migration" in x:
        return "Database"
    return "Backend"


def lines(v):
    if not v:
        return []
    a = [f"{k} · {x}" for k, x in v.snapshot.items() if x is not None]
    for field, x in (v.result or {}).items():
        for item in x if isinstance(x, list) else [x]:
            a.append(field + " · " + json.dumps(item, sort_keys=True, ensure_ascii=False))
    return a


def compare(before, after):
    a, b = lines(before), lines(after)
    return [
        {"change": op, "before": a[i:j], "after": b[k:l]}
        for op, i, j, k, l in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes()
        if op != "equal"
    ]


def analyze(s, m, rid, vid=None, previous=None):
    r, v = version(s, m, rid, vid)
    versions = s.scalars(
        scoped(Version, m)
        .where(Version.requirement_id == r.id, Version.number <= v.number)
        .order_by(Version.number.desc())
    ).all()
    before = (
        next((x for x in versions if x.id == str(previous) and x.number < v.number), None)
        if previous
        else versions[1]
        if len(versions) > 1
        else None
    )
    check(not previous or before, "Not found", 404)
    q = v.snapshot["title"] + " " + v.snapshot["original"][:500]
    related = sorted(
        [
            {
                "id": x.id,
                "title": x.title,
                "url": req_url(x),
                "score": round(similar(q, x.title + " " + x.original), 3),
            }
            for x in s.scalars(scoped(Requirement, m).where(Requirement.id != r.id))
            if similar(q, x.title + " " + x.original) > 0.15
        ],
        key=lambda x: -x["score"],
    )[:6]
    items = {}

    def evidence(name, component, reason, url, found):
        items.setdefault(name, []).append(
            {"component": component, "reason": reason, "source": url, "evidence": found}
        )

    evidence("Business", v.snapshot["title"], "request", req_url(r), v.snapshot["original"][:180])
    relevant = [x.id for x in versions] + list(
        s.scalars(
            scoped(Version, m)
            .with_only_columns(Version.id)
            .where(Version.requirement_id.in_([x["id"] for x in related]))
        )
    )
    issues = s.scalars(
        scoped(Issue, m).where(Issue.version_id.in_(relevant), Issue.key.is_not(None))
    ).all()
    for i in issues:
        evidence(
            "Integration",
            i.key,
            "linked_jira",
            i.url if i.mode == "Live" else "/requirements?jira=" + i.key,
            i.key,
        )
    for x in s.scalars(scoped(Link, m).where(Link.version_id.in_(relevant), Link.state == "Confirmed")):
        for path in x.files:
            evidence(area(path), path, "changed_file", "/github?link=" + x.id, x.sha)
    for x in related:
        evidence("Dependency", x["title"], "similar_request", x["url"], x["title"])
    for x, affected_id in s.execute(
        select(Case, Version.requirement_id)
        .join(Plan, Case.plan_id == Plan.id)
        .join(Version, Version.id == Plan.version_id)
        .where(
            Case.organization_id == m.organization_id,
            Version.organization_id == m.organization_id,
            Case.plan_id.in_(
                scoped(Plan, m).with_only_columns(Plan.id).where(Plan.version_id.in_(relevant))
            ),
            Case.confirmed_by.is_not(None),
        )
    ):
        evidence("Testing", x.title, "linked_case", "/tests?rid=" + affected_id, x.expected)
    if re.search("權限|代理|安全|登入|角色|access|permission|sso", q, re.IGNORECASE):
        evidence("Security", v.snapshot["title"], "access_review", req_url(r), q[:160])
    if v.snapshot.get("delivery"):
        evidence(
            "Schedule", v.snapshot["delivery"], "requested_date", req_url(r), v.snapshot["delivery"]
        )
    hits = search(s, m, q)
    docs = permitted(s, m)
    for did in dict.fromkeys(h["id"] for h in hits):
        doc = docs.get(did)
        if doc:
            for dim, component in static(doc.kind, doc.body):
                evidence(
                    dim,
                    component,
                    "document_match",
                    "/knowledge?doc=" + did,
                    doc.title + " v" + str(doc.revision),
                )
    actions = {
        "Business": "validate_scope",
        "Frontend": "review_ui",
        "Backend": "review_logic",
        "Database": "review_schema",
        "API": "review_contract",
        "Security": "review_permissions",
        "Integration": "verify_integration",
        "Testing": "retest",
        "Schedule": "confirm_date",
        "Dependency": "check_dependency",
    }
    dimensions = []
    for label, action in actions.items():
        data = items.get(label, [])
        dimensions.append(
            {
                "dimension": label,
                "level": ("High" if label in ("Security", "Database") else "Medium")
                if data
                else "Unknown",
                "components": data,
                "confidence": ("High" if label == "Business" else "Low") if data else "Unknown",
                "classification": ("Confirmed" if label == "Business" else "Inferred")
                if data
                else "Unknown",
                "action": action,
                "action_type": "Proposed",
                "owner": s.get(User, r.owner_id).name if label == "Business" else None,
                "verification": "Pending",
            }
        )
    verified = s.scalar(
        scoped(Assessment, m)
        .where(Assessment.version_id == v.id, Assessment.previous_id == (before.id if before else None))
        .order_by(Assessment.created_at.desc())
    )
    if verified:
        import hashlib

        for item in dimensions:
            fingerprint = hashlib.sha256(json.dumps(item, sort_keys=True).encode()).hexdigest()
            if verified.data.get(item["dimension"]) == fingerprint:
                item["verification"] = "Confirmed"
    return {
        "dimensions": dimensions,
        "related": related,
        "changes": compare(before, v),
        "from_version": before.number if before else None,
        "version": v.number,
        "previous_id": before.id if before else None,
        "versions": [{"id": x.id, "number": x.number} for x in versions],
    }


@router.get("/impact/{rid}")
def impact(rid: UUID, s: DB, m: Actor, vid: UUID | None = None, previous: UUID | None = None):
    return analyze(s, m, rid, vid, previous)


class Verify(Target):
    previous: UUID | None = None
    dimensions: list[str]


@router.post("/impact/verify")
def verify(body: Verify, s: DB, m: Editor):
    import hashlib

    r, v = version(s, m, body.requirement_id, body.version_id, True)
    result = analyze(s, m, r.id, v.id, body.previous)
    data = {}
    for item in result["dimensions"]:
        if item["dimension"] in body.dimensions and item["components"]:
            item["verification"] = "Pending"
            data[item["dimension"]] = hashlib.sha256(
                json.dumps(item, sort_keys=True).encode()
            ).hexdigest()
    check(data, "No evidence", 409)
    add(
        s,
        m,
        Assessment,
        version_id=v.id,
        previous_id=result["previous_id"],
        analyst_id=m.user_id,
        data=data,
    )
    log(s, m, "impact-verified", r, dimensions=list(data), version=v.number)
    s.commit()
    return {"verified": list(data)}
