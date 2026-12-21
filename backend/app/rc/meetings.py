import re
from datetime import date, timedelta
from typing import Literal
from uuid import UUID

from fastapi import APIRouter
from pydantic import Field

from ..auth import DB, Actor, Editor, check, log
from ..db import Requirement
from ..jira_read import today
from ..requests import Input, insert, scoped
from .common import Body, Text, get, public
from .knowledge import index_document, similar
from .models import Document
from .sources import GraphAdapter, authorized, still_visible

router = APIRouter()
DEMO_TEXT = """需求：客戶要求代理主管下載部門報表，代理權限有效期為七天。
決議：到期後拒絕下載。
待辦：補上權限測試。負責人：Jamie，期限：{deadline}
待辦：確認代理授權的稽核欄位。
風險：歷史規格只有三天。
依賴：身分管理團隊提供代理名單。
問題：撤權是否即時生效？
追蹤：請 QA 確認回歸範圍。"""
LABELS = {
    "decisions": "決議|決定|agreed|decided|decision",
    "actions": "待辦|行動|action|todo|負責人|owner",
    "questions": "問題|待確認|question|[?？]",
    "requirements": "需求|要求|需要|require|request",
    "risks": "風險|risk|blocked",
    "dependencies": "依賴|相依|depend",
    "followups": "追蹤|後續|follow.up",
}


def digest(body, states=None):
    lines = [
        line.strip()
        for line in body.splitlines()
        if line.strip() and not re.match(r"WEBVTT|^\d+$|.*-->", line.strip())
    ]
    groups = {
        k: [x for x in lines if re.search(pattern, x, re.IGNORECASE)][:25]
        for k, pattern in LABELS.items()
    }
    tasks = []
    for n, x in enumerate(groups["actions"]):
        owner = re.search(r"(?:負責人|owner)\s*[:：=]\s*([^,，。;；]+)", x, re.IGNORECASE)
        due = re.search(r"(?:期限|截止|due)\s*[:：=]?\s*(\d{4}-\d\d-\d\d)", x, re.IGNORECASE)
        try:
            day = date.fromisoformat(due[1]).isoformat() if due else None
        except ValueError:
            day = None
        tasks.append(
            {
                "task": x.split("。")[0],
                "owner": owner[1].strip() if owner else None,
                "due": day,
                "evidence": x,
                "status": (states or {}).get(str(n), "Open"),
            }
        )
    groups["actions"] = tasks
    first = (groups["requirements"] or lines or [""])[0]
    stats = (len(groups["decisions"]), len(tasks), len(groups["questions"]))
    cn = "會議共有 {} 項決議、{} 項待辦和 {} 項未決問題。".format(*stats)
    en = "Meeting summary · {} decisions, {} actions and {} open questions.".format(*stats)
    pending = "\n".join(x["task"] for x in tasks if x["status"] != "Done")
    return dict(
        **groups,
        zh=cn + "\n" + first,
        en=en + "\n" + first,
        jira=first + "\n" + "\n".join(groups["decisions"]),
        mail="請協助確認會議待辦及未決事項。\n" + pending + "\n" + "\n".join(groups["questions"]),
        mail_en="Please review these actions and open questions.\n"
        + pending
        + "\n"
        + "\n".join(groups["questions"]),
    )


class Meeting(Body):
    title: Text
    mode: Literal["Manual", "Mock", "Live"]
    notes: str = Field(default="", max_length=100000)
    meeting: str = Field(default="", max_length=400)
    transcript: str = Field(default="", max_length=400)
    consent: bool = False


@router.post("/meetings")
def create(body: Meeting, s: DB, m: Editor):
    content = body.notes
    if body.mode == "Live":
        authorized(s, m, "GRAPH")
        check(body.consent and body.meeting and body.transcript, "Explicit authorization required", 403)
        content = GraphAdapter().transcript(body.meeting, body.transcript)
    if body.mode == "Mock":
        check(m.demo, "Demo only")
        content = DEMO_TEXT.format(deadline=today() + timedelta(days=4))
    check(content.strip(), "Missing notes", 422)
    item = index_document(
        s,
        m,
        body.title,
        content,
        "Meeting",
        access="private",
        mode=body.mode,
        meta={"meeting": body.meeting, "transcript": body.transcript},
    )
    log(s, m, "meeting-import", document=item.id, mode=body.mode)
    s.commit()
    return {"id": item.id}


def owned(s, m, d):
    return (
        d.kind == "Meeting"
        and d.owner_id == m.user_id
        and d.active
        and (d.mode != "Live" or still_visible(s, m, d))
    )


@router.get("/meetings")
def meetings(s: DB, m: Actor):
    docs = s.scalars(
        scoped(Document, m)
        .where(Document.kind == "Meeting", Document.owner_id == m.user_id, Document.active.is_(True))
        .order_by(Document.created_at.desc())
    ).all()
    reqs = s.scalars(scoped(Requirement, m)).all()
    rows = []
    for x in docs:
        if not owned(s, m, x):
            continue
        result = digest(x.body, x.metadata_json.get("states"))
        candidates = sorted(
            [
                {"title": r.title, "rid": r.id, "score": similar(result["jira"], r.title + r.original)}
                for r in reqs
            ],
            key=lambda z: -z["score"],
        )
        rows.append(
            dict(
                **public(x, "mode", "title", "body"),
                summary=result,
                related=[y for y in candidates[:5] if y["score"] > 0.1],
                requirement_id=x.metadata_json.get("rid"),
            )
        )
    return rows


@router.patch("/meetings/{did}/actions/{n}")
def done(did: UUID, n: int, status: Literal["Open", "In Progress", "Done"], s: DB, m: Editor):
    x = get(s, m, Document, did, True)
    check(owned(s, m, x) and 0 <= n < len(digest(x.body)["actions"]), "Not found", 404)
    x.metadata_json = {
        **x.metadata_json,
        "states": {**x.metadata_json.get("states", {}), str(n): status},
    }
    log(s, m, "meeting-task", document=x.id, status=status)
    s.commit()
    return {"status": status}


@router.post("/meetings/{did}/draft")
def draft(did: UUID, s: DB, m: Editor, confirm: bool = False):
    x = get(s, m, Document, did, True)
    check(owned(s, m, x), "Not found", 404)
    check(confirm, "Confirm organization sharing", 422)
    if not x.metadata_json.get("rid"):
        result = digest(x.body)
        r = insert(
            s,
            m,
            Input(
                title=x.title[:200],
                source="Meeting",
                project="Meetings",
                customer="Internal",
                original=result["jira"][:30000],
            ),
        )
        x.metadata_json = {**x.metadata_json, "rid": r.id}
        log(s, m, "meeting-draft", r, document=x.id)
        s.commit()
    return {"id": x.metadata_json["rid"]}
