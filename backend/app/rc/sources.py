"""唯讀來源。Live 使用限定租戶的 OAuth 委派憑證，轉需求需明確確認。"""

import re
from datetime import UTC
from html.parser import HTMLParser
from typing import Literal
from urllib.parse import quote
from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import Field

from ..auth import DB, Actor, Admin, Editor, check, log
from ..db import Org, env
from ..requests import Input, insert, scoped
from . import providers as p
from .common import Body, add, get, public
from .knowledge import index_document
from .models import Source

router = APIRouter()


def settings(s, m):
    slug = s.get(Org, m.organization_id).slug
    return {
        k: {
            "enabled": p.allowed(k, slug),
            "configured": bool(p.credential(v)),
            "mode": "Live" if p.allowed(k, slug) and p.credential(v) else "Mock",
        }
        for k, v in [
            ("GITHUB", "GITHUB_INSTALLATION_TOKEN"),
            ("SALESFORCE", "SALESFORCE_ACCESS_TOKEN"),
            ("CONFLUENCE", "CONFLUENCE_TOKEN"),
            ("GRAPH", "GRAPH_TOKEN"),
        ]
    }


@router.get("/integrations")
def status(s: DB, m: Actor):
    return {
        "providers": settings(s, m),
        "github_webhook": bool(p.credential("GITHUB_WEBHOOK_SECRET")),
        "vector": env("PGVECTOR_ENABLED") == "true",
        "github_interval": int(env("GITHUB_SYNC_SECONDS", "900")),
    }


def authorized(s, m, name):
    check(m.role == "Admin" and p.allowed(name, s.get(Org, m.organization_id).slug))
    if name in ("CONFLUENCE", "GRAPH"):
        check(m.id == env(name + "_MEMBER_ID"), "Delegation required", 403)


class SalesforceAdapter:
    def __init__(self, slug):
        self.slug = slug

    def query(self, org, query):
        base = env("SALESFORCE_URL", "").rstrip("/")
        version = env("SALESFORCE_VERSION", "v61.0")
        if (
            org != self.slug
            or not p.allowed("SALESFORCE", org)
            or not re.fullmatch(r"https://[\w.-]+\.my\.salesforce\.com", base)
            or not re.fullmatch(r"v\d+\.\d+", version)
        ):
            raise p.Upstream("not_configured")
        with p.session(base, p.credential("SALESFORCE_ACCESS_TOKEN")) as c:
            path = "/services/data/" + version + "/query"
            data = p.read(c, path, {"q": query})
            rows = list(data["records"])
            while data.get("nextRecordsUrl"):
                next_path = data["nextRecordsUrl"]
                if (
                    not re.fullmatch(r"/services/data/v\d+\.\d+/query/[\w-]+", next_path)
                    or len(rows) > 5000
                ):
                    raise p.Upstream("oversize")
                data = p.read(c, next_path)
                rows.extend(data["records"])
            return rows

    def customer(self, organization_id, external_id):
        check(re.fullmatch("[A-Za-z0-9]{15,18}", external_id), "Invalid account", 422)
        return self.query(organization_id, "SELECT Id,Name FROM Account WHERE Id='" + external_id + "'")[
            0
        ]

    def cases(self, since):
        base = "SELECT Id,CaseNumber,Subject,Description,Priority,Status,CreatedDate,LastModifiedDate,AccountId,Account.Name,Contact.Name FROM Case"
        cases = self.query(
            self.slug,
            base
            + (" WHERE LastModifiedDate >= " + since if since else "")
            + " ORDER BY LastModifiedDate",
        )
        ids = {
            x["AccountId"] for x in cases if re.fullmatch("[A-Za-z0-9]{15,18}", x.get("AccountId") or "")
        }
        deals = (
            self.query(
                self.slug,
                "SELECT Id,Name,StageName,AccountId FROM Opportunity WHERE AccountId IN ('"
                + "','".join(sorted(ids))
                + "')",
            )
            if ids
            else []
        )
        return [
            {
                "id": x["Id"],
                "number": x["CaseNumber"],
                "title": p.clean(x["Subject"]),
                "description": p.clean(x["Description"]),
                "account": p.clean((x.get("Account") or {}).get("Name")),
                "contact": p.clean((x.get("Contact") or {}).get("Name")),
                "opportunities": [
                    {"name": p.clean(d["Name"]), "stage": d["StageName"]}
                    for d in deals
                    if d["AccountId"] == x["AccountId"]
                ],
                "priority": x["Priority"],
                "status": x["Status"],
                "created": x["CreatedDate"],
                "modified": x["LastModifiedDate"],
            }
            for x in cases
        ]


def mock_cases(refresh):
    return [
        {
            "id": "DEMO-CASE-7",
            "number": "0007",
            "title": "代理主管下載報表",
            "description": "代理主管需要七天的報表下載權限，跨部門拒絕。",
            "account": "Demo · Orion",
            "contact": "Jamie",
            "opportunities": [{"name": "Analytics", "stage": "Proposal"}],
            "priority": "High",
            "status": "Working" if refresh else "New",
            "created": "2026-02-01T00:00:00Z",
            "modified": "2026-02-03T00:00:00Z" if refresh else "2026-02-01T00:00:00Z",
        }
    ]


@router.get("/crm")
def crm(s: DB, m: Actor):
    items = s.scalars(
        scoped(Source, m).where(Source.provider == "Salesforce").order_by(Source.updated_at.desc())
    )
    return [
        public(x, "external", "mode", "data", "history", "requirement_id", "updated_at") for x in items
    ]


@router.post("/crm/sync")
def sync_crm(s: DB, m: Editor, mode: Literal["Mock", "Live"] = "Mock", full: bool = False):
    check(mode != "Mock" or m.demo, "Demo only")
    existing = {
        x.external: x
        for x in s.scalars(scoped(Source, m).where(Source.provider == "Salesforce", Source.mode == mode))
    }
    since = max([x.data["modified"] for x in existing.values()], default=None)
    if mode == "Live":
        authorized(s, m, "SALESFORCE")
        if since:
            from .common import utc

            since = utc(since).replace(tzinfo=UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
        cases = SalesforceAdapter(s.get(Org, m.organization_id).slug).cases(None if full else since)
    else:
        cases = mock_cases(bool(existing))
    changes = 0
    for x in cases:
        old = existing.get(x["id"])
        if old:
            if old.data == x or x["modified"] < old.data["modified"]:
                continue
            old.history = [*old.history, old.data]
            old.data = x
        else:
            existing[x["id"]] = add(
                s, m, Source, provider="Salesforce", mode=mode, external=x["id"], data=x
            )
        changes += 1
    log(s, m, "crm-sync", mode=mode, changes=changes)
    s.commit()
    return {"changes": changes, "seen": len(cases)}


@router.post("/crm/{sid}/draft")
def draft(sid: UUID, s: DB, m: Editor, confirm: bool = False):
    check(confirm, "Confirmation required", 422)
    x = get(s, m, Source, sid, True)
    check(x.provider == "Salesforce", "Not found", 404)
    d = x.data
    if not x.requirement_id:
        r = insert(
            s,
            m,
            Input(
                title=(d["title"] or d["number"])[:200],
                customer=(d["account"] or "Salesforce")[:200],
                project="Salesforce",
                original=(d["description"] or d["title"] or d["number"])
                + "\nSalesforce · "
                + x.external,
                source="Support Ticket",
            ),
        )
        x.requirement_id = r.id
        log(s, m, "crm-import", r, external=x.external)
        s.commit()
    return {"id": x.requirement_id}


class Extract(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)


class ConfluenceAdapter:
    def page(self, page_id):
        cloud_id = env("CONFLUENCE_CLOUD_ID", "")
        if not re.fullmatch(r"[A-Za-z0-9-]{1,80}", cloud_id) or not re.fullmatch(r"\d+", page_id):
            raise p.Upstream("not_configured")
        with p.session(
            "https://api.atlassian.com/ex/confluence/" + cloud_id + "/wiki/api/v2/",
            p.credential("CONFLUENCE_TOKEN"),
        ) as c:
            data = p.read(c, "pages/" + page_id, {"body-format": "storage"})
        if str(data["id"]) != page_id or data["status"] != "current":
            raise p.Upstream("denied")
        parser = Extract()
        parser.feed(data["body"]["storage"]["value"])
        return data["title"], " ".join(parser.parts)[:120000], data["version"]["number"]

    def publish(self, organization_id, version_id):
        raise PermissionError("Read only")


class GraphAdapter:
    def transcript(self, meeting, transcript):
        with p.session("https://graph.microsoft.com/v1.0/", p.credential("GRAPH_TOKEN")) as c:
            path = (
                "me/onlineMeetings/"
                + quote(meeting, safe="")
                + "/transcripts/"
                + quote(transcript, safe="")
                + "/content"
            )
            return p.read(c, path, {"$format": "text/vtt"}, raw=True)[:120000]


def still_visible(s, m, x):
    try:
        if x.owner_id != m.user_id:
            return False
        meta = x.metadata_json
        if x.kind == "Confluence":
            authorized(s, m, "CONFLUENCE")
            _, _, rev = ConfluenceAdapter().page(meta["page"])
            return rev == meta["revision"]
        if x.kind == "Meeting":
            authorized(s, m, "GRAPH")
            return GraphAdapter().transcript(meta["meeting"], meta["transcript"]) == x.body
    except (HTTPException, p.Upstream, ValueError, AttributeError, KeyError, TypeError):
        return False
    return False


class Page(Body):
    mode: Literal["Mock", "Live"] = "Mock"
    page: str = Field(pattern=r"^\d{1,30}$")
    revised: bool = False


@router.post("/knowledge/confluence")
def confluence(body: Page, s: DB, m: Editor):
    check(body.mode != "Mock" or m.demo, "Demo only")
    if body.mode == "Live":
        authorized(s, m, "CONFLUENCE")
        title, content, revision = ConfluenceAdapter().page(body.page)
    else:
        title = "Demo · 報表下載權限規格"
        revision = 2 if body.revised else 1
        content = (
            "代理主管可下載所屬部門報表。代理權限有效期為"
            + ("七天" if body.revised else "三天")
            + "。必須驗證到期日及角色。"
        )
    item = index_document(
        s,
        m,
        title,
        content,
        "Confluence",
        body.mode + "/wiki/" + body.page,
        "private",
        body.mode,
        {"page": body.page, "revision": revision},
    )
    log(s, m, "wiki-import", document=item.id, revision=revision)
    s.commit()
    return {"id": item.id, "revision": item.revision}


@router.get("/audit")
def audit(s: DB, m: Admin):
    from sqlalchemy import select

    from ..db import Audit, User

    rows = s.execute(
        select(Audit, User.name)
        .join(User, User.id == Audit.user_id)
        .where(Audit.organization_id == m.organization_id)
        .order_by(Audit.created_at.desc())
        .limit(500)
    )
    return [
        dict(
            **public(x, "action", "requirement_id"),
            user=name,
            details={
                k: v
                for k, v in x.details.items()
                if k
                in (
                    "version",
                    "tool",
                    "status",
                    "mode",
                    "phase",
                    "code",
                    "changes",
                    "repo",
                    "document",
                    "decision",
                    "role",
                )
            },
        )
        for x, name in rows
    ]
