"""文件先套用組織與可見性條件，再以索引與本機雙語概念向量比對。"""

import hashlib
import math
import re
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Query
from pydantic import Field
from sqlalchemy import or_, select, text

from ..auth import DB, Actor, Editor, check, log
from ..db import Requirement, env, uuid
from ..requests import scoped
from .common import Body, Text, add, get, public
from .models import Chunk, Document

router = APIRouter()
CONCEPTS = [
    "報表 報告 report reports reporting",
    "權限 permission permissions authorization 授權 角色 access role",
    "下載 匯出 download export",
    "代理 delegate delegation proxy 代班",
    "七天 7天 7日 7days 一週 week",
    "到期 期限 expiry expiration expires deadline",
    "部門 department team",
    "單一登入 登入 sso identity login",
    "退款 退貨 refund return",
    "同步 連動 sync integration 串接",
    "語言 language localization i18n",
    "客戶 customer account",
    "資料庫 database table schema SQL",
    "資安 安全 security risk 風險",
    "會議 meeting transcript",
    "驗收 testing test uat 測試",
    "介面 api endpoint route",
    "延遲 delay 逾期 overdue",
    "缺陷 defect bug",
    "salesforce crm 客戶關係",
    "前端 frontend vue ui",
    "後端 backend server",
    "決議 結論 decision decided",
]


def tokens(value):
    value = value.casefold()
    parts = re.findall(r"[a-z0-9_]+|[\u3400-\u9fff]+", value)
    return {
        t
        for x in parts
        for t in ([x] if x.isascii() or len(x) < 2 else [x[i : i + 2] for i in range(len(x) - 1)])
    }


def embedding(value):
    value = value.casefold().replace(" ", "")
    v = [0.0] * 96
    for i, words in enumerate(CONCEPTS):
        if any(x.lower() in value for x in words.split()):
            v[i] = 3.0
    for word in tokens(value):
        v[32 + hashlib.sha256(word.encode()).digest()[0] % 64] += 0.12
    norm = math.sqrt(sum(n * n for n in v)) or 1
    return [round(x / norm, 6) for x in v]


def visible(s, m):
    return scoped(Document, m).where(
        Document.active.is_(True), or_(Document.access == "team", Document.owner_id == m.user_id)
    )


def permitted(s, m, kind=None):
    q = visible(s, m)
    if kind:
        q = q.where(Document.kind == kind)
    items = s.scalars(q.order_by(Document.created_at.desc())).all()
    # Live 的每個頁面皆使用原讀者的委派憑證重新確認，失敗即排除。
    if any(x.mode == "Live" for x in items):
        from .sources import still_visible

        items = [x for x in items if x.mode != "Live" or still_visible(s, m, x)]
    return {x.id: x for x in items}


def index_document(s, m, title, body, kind, source="", access="team", mode="Manual", meta=None):
    source = source or "local/" + uuid()
    old = s.scalar(
        scoped(Document, m)
        .where(Document.source == source, Document.owner_id == m.user_id)
        .order_by(Document.revision.desc())
        .limit(1)
        .with_for_update()
    )
    if (
        old
        and old.active
        and old.body == body
        and old.title == title
        and old.access == access
        and old.metadata_json == (meta or {})
    ):
        return old
    if old:
        old.active = False
    doc = add(
        s,
        m,
        Document,
        kind=kind,
        title=title,
        source=source,
        access=access,
        body=body,
        revision=old.revision + 1 if old else 1,
        owner_id=m.user_id,
        mode=mode,
        metadata_json=meta or {},
    )
    for n, start in enumerate(range(0, len(body), 600)):
        part = body[start : start + 700]
        s.add(
            Chunk(
                organization_id=m.organization_id,
                document_id=doc.id,
                position=n,
                content=part,
                vector=embedding(title + " " + part),
            )
        )
    s.flush()
    return doc


def similar(a, b):
    x = tokens(a)
    y = tokens(b)
    return len(x & y) / max(len(x), 1)


def conflict(a, b):
    def numbers(x):
        return set(
            re.findall(
                r"(\d+)\s*(?:天|日|days?|小時|hours?)",
                x.replace("七", "7").replace("三", "3").replace("十", "10"),
            )
        )

    neg = lambda x: bool(re.search(r"不可|禁止|不得|must not|deny|cannot", x, re.IGNORECASE))
    return bool(
        similar(a, b) > 0.08
        and ((numbers(a) and numbers(b) and numbers(a).isdisjoint(numbers(b))) or neg(a) != neg(b))
    )


def search(s, m, q, kind=None, limit=10):
    allowed = permitted(s, m, kind)
    if not allowed:
        return []
    v = embedding(q)
    rows = s.scalars(scoped(Chunk, m).where(Chunk.document_id.in_(allowed))).all()
    vectors = {}
    if (
        s.bind.dialect.name == "postgresql"
        and env("PGVECTOR_ENABLED") == "true"
        and s.scalar(text("SELECT 1 FROM pg_extension WHERE extname='vector'"))
    ):
        distance = text("1 - (CAST(CAST(vector AS text) AS vector) <=> CAST(:query AS vector))")
        vectors = dict(
            s.execute(
                select(Chunk.id, distance).where(
                    Chunk.organization_id == m.organization_id, Chunk.document_id.in_(allowed)
                ),
                {"query": str(v)},
            )
            .tuples()
            .all()
        )
    results = []
    for part in rows:
        doc = allowed[part.document_id]
        score = similar(q, doc.title + " " + part.content)
        cosine = vectors.get(part.id)
        if cosine is None:
            cosine = sum(a * b for a, b in zip(v, part.vector, strict=True))
        if score == 0 and cosine < 0.28:
            continue
        results.append(
            {
                "id": doc.id,
                "title": doc.title,
                "kind": doc.kind,
                "revision": doc.revision,
                "quote": part.content,
                "chunk": part.position + 1,
                "source": "/knowledge?doc=" + doc.id,
                "updated": doc.created_at,
                "keyword": round(score, 4),
                "semantic": round(cosine, 4),
                "score": round(score * 0.6 + cosine * 0.4, 4),
                "conflict": conflict(q, part.content),
            }
        )
    return sorted(results, key=lambda x: -x["score"])[:limit]


class Upload(Body):
    title: Text
    body: str = Field(min_length=1, max_length=120000)
    kind: Literal[
        "Specification",
        "OpenAPI",
        "Architecture",
        "Jira",
        "History",
        "Notes",
        "Code",
        "Diff",
        "SQL",
        "Confluence draft",
    ]
    access: Literal["team", "private"] = "private"
    previous: UUID | None = None


@router.post("/knowledge")
def upload(body: Upload, s: DB, m: Editor):
    source = ""
    if body.previous:
        old = get(s, m, Document, body.previous, True)
        check(old.owner_id == m.user_id and old.active and old.mode == "Manual", "Not found", 404)
        source = old.source
    doc = index_document(s, m, body.title, body.body, body.kind, source, body.access)
    log(s, m, "document-index", document=doc.id, revision=doc.revision)
    s.commit()
    return {"id": doc.id, "revision": doc.revision}


@router.post("/knowledge/{did}/revoke")
def revoke(did: UUID, s: DB, m: Editor):
    doc = get(s, m, Document, did, True)
    check(doc.owner_id == m.user_id or m.role == "Admin", "Not found", 404)
    doc.active = False
    log(s, m, "document-revoke", document=doc.id)
    s.commit()
    return {"active": False}


@router.get("/knowledge")
def knowledge(
    s: DB, m: Actor, q: str = Query("", max_length=500), kind: str | None = None, doc: UUID | None = None
):
    items = permitted(s, m, kind)
    selected = items.get(str(doc))
    check(not doc or selected, "Not found", 404)
    hits = search(s, m, q, kind) if q.strip() else []
    related = []
    if q.strip():
        for x in s.scalars(scoped(Requirement, m)):
            score = similar(q, x.title + x.original)
            if score > 0.1:
                related.append(
                    {
                        "title": x.title,
                        "number": x.number,
                        "score": score,
                        "source": "/requirements/" + x.id,
                    }
                )
    history = []
    if selected:
        history = [
            x
            for x in s.scalars(
                scoped(Document, m)
                .where(Document.owner_id == selected.owner_id, Document.source == selected.source)
                .order_by(Document.revision.desc())
            )
            if x.owner_id == m.user_id or x.id == selected.id
        ]
    return {
        "items": [
            dict(
                **public(x, "kind", "title", "access", "mode", "revision"), mine=x.owner_id == m.user_id
            )
            for x in items.values()
        ],
        "selected": public(selected, "kind", "title", "body", "source", "access", "mode", "revision")
        if selected
        else None,
        "versions": [public(x, "revision") for x in history],
        "matches": hits,
        "answer": hits[0]["quote"] if hits else None,
        "solutions": [x for x in hits if x["kind"] in ("History", "Jira", "Architecture")],
        "related": sorted(related, key=lambda x: -x["score"])[:8],
    }
