"""僅限私人站。先預覽最小資料，再由使用者逐次確認。佇列只傳工作識別碼。"""

import json
import re
from datetime import date, timedelta
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException
from fastapi.encoders import jsonable_encoder
from pydantic import Field, StrictBool
from sqlalchemy import select, update

from .. import nova, workflow
from ..auth import DB, Actor, check, log
from ..db import Member, Org, Session, env, now
from ..requests import modes, scoped
from . import briefing, copilot, impact, risk
from .common import Body, version
from .models import AdviceJob
from .trace import matrix

router = APIRouter(prefix="/advice")
TTL = timedelta(minutes=15)


class Preview(Body):
    kind: Literal["assistant", "focus", "risk", "delay", "weekly", "impact", "followup", "tests"]
    question: str | None = Field(None, min_length=1, max_length=700)
    proposal: str | None = Field(None, max_length=6000)
    project: str | None = Field(None, max_length=200)
    rid: UUID | None = None
    vid: UUID | None = None
    previous: UUID | None = None
    criteria: list[UUID] = Field(default_factory=list, max_length=200)
    start: date | None = None
    end: date | None = None
    en: bool = False


class Confirm(Body):
    confirm_bedrock: StrictBool


def allowed(s, m):
    return nova.enabled(s.get(Org, m.organization_id), m) and modes(s, m)["ai"] == "Bedrock"


def fields(row, keys):
    return {k: row[k] for k in keys.split() if row.get(k) is not None}


def facts(s, m, body):
    kind = body.kind
    project = body.project or ""
    rid = str(body.rid or "")
    if kind == "weekly":
        return briefing.report(s, m, project, body.start, body.end, facts=True)
    if kind == "assistant":
        check(body.question, "Question required", 422)
        result = copilot.dispatch(
            s, m, copilot.Ask(question=body.question, rid=body.rid, project=project, en=body.en)
        )
        # 文件只保留命中數，原文、來源網址及程式碼不傳給模型。
        data = {"question": body.question, "matches": result["total"]}
        if result["tool"] != "search_knowledge_base":
            data["summary"] = result["conclusion"]
            data["next_step"] = result["action"]
            data["limitations"] = result["missing"]
            data["records"] = [fields(x, "label detail") for x in result["sources"]]
        return data
    if kind in ("impact", "followup", "tests"):
        check(body.rid, "Select requirement", 422)
        _, v = version(s, m, body.rid, body.vid)
        data = {"title": v.snapshot["title"], "version": v.number}
        if kind == "followup":
            questions = [
                q["content"]
                for q in (v.result or {}).get("questions", [])
                if not q.get("answer", "").strip()
            ]
            check(questions, "No unanswered questions", 422)
            return {**data, "questions": questions[:20]}
        if kind == "tests":
            selected = {str(i) for i in body.criteria}
            rows = [
                x
                for x in matrix(s, m, body.rid, v.id)
                if x["ac_id"] and (not selected or x["ac_id"] in selected)
            ]
            check(
                rows and len(rows) <= 20 and (not selected or len(rows) == len(selected)),
                "Select up to 20 criteria",
                422,
            )
            return {**data, "criteria": [fields(x, "fr ac criterion") for x in rows]}
        result = impact.analyze(s, m, body.rid, v.id, body.previous)
        data["dimensions"] = [fields(x, "dimension level verification") for x in result["dimensions"]]
        data["current"] = fields(v.snapshot, "original delivery")
        if body.proposal:
            data["proposal"] = body.proposal
        elif result["previous_id"]:
            _, old = version(s, m, body.rid, result["previous_id"])
            data["previous"] = fields(old.snapshot, "title original delivery")
            data["from_version"] = old.number
            for key, item in (("previous", old), ("current", v)):
                data[key]["requirements"] = [
                    x["content"] for x in (item.result or {}).get("functional", [])
                ][:12]
        return data
    brief = briefing.summarize(s, m)
    items = [
        x
        for x in brief["items"]
        if (not rid or x["id"] == rid) and (not project or x["project"] == project)
    ]
    check(not rid or items, "Not found", 404)
    projects = [
        x
        for x in brief["projects"]
        if (not project or x["name"] == project) and (not rid or x["name"] == items[0]["project"])
    ]
    check(not project or projects, "Not found", 404)
    check(items or projects, "No project data", 422)
    if kind == "focus":
        items = briefing.daily_items(brief, rid, project)
        check(items, "No priority items", 422)
    data = {"today": brief["today"]}
    if kind == "delay":
        check(project and projects[0]["delay"], "Refresh project", 409)
        delay = projects[0]["delay"]
        data["project"] = project
        data["forecast"] = fields(delay, "due estimated days cycle late_plan milestones")
        titles = {x["id"]: x["title"] for x in delay["tasks"]}
        data["tasks"] = [
            {
                **fields(x, "title due finish overdue blocked buffer_days"),
                "depends_on": [titles.get(i, "Prerequisite") for i in x["requires"][:5]],
            }
            for x in delay["tasks"][:12]
        ]
        data["missing_estimates"] = len(delay["missing"])
        return data
    if kind == "risk":
        ids = {x["id"] for x in items if x["number"]}
        rows = [
            r
            for r in risk.listing(s, m, body.en)["items"]
            if not (project or rid) or r.get("requirement_id") in ids
        ]
        data["risks"] = [fields(x, "title score severity status due") for x in rows[:10]]
    data["projects"] = [
        fields(x, "name risk due status finished units accepted waiting late") for x in projects[:12]
    ]
    data["priorities"] = [
        fields(x, "number project title next_task due action reason risk uat late source_checks")
        for x in items[:15]
    ]
    return data


def redact(value):
    if isinstance(value, dict):
        return {k: redact(v) for k, v in value.items()}
    if isinstance(value, list):
        return [redact(x) for x in value]
    if isinstance(value, str):
        return re.sub(
            r"(?i)https?://\S+|[\w.+-]+@[\w.-]+\.\w+|(?:bearer\s+|(?:password|token|api[_-]?key|密碼)\s*[:=]\s*)\S+|(?:AKIA|ASIA)[0-9A-Z]{16}",
            "[redacted]",
            value,
        )
    return value


def owned(s, m, jid, lock=False):
    check(allowed(s, m))
    q = scoped(AdviceJob, m).where(AdviceJob.id == str(jid), AdviceJob.member_id == m.id)
    job = s.scalar(q.with_for_update() if lock else q)
    check(job and job.created_at >= now() - TTL, "Preview expired", 404)
    return job


@router.post("/preview")
def preview(body: Preview, s: DB, m: Actor):
    check(allowed(s, m))
    context = redact(jsonable_encoder(facts(s, m, body)))
    event = {"kind": body.kind, "context": context, "language": "en" if body.en else "zh"}
    check(len(json.dumps(event, ensure_ascii=False).encode()) <= 48000, "Bedrock input too long", 422)
    s.execute(
        update(AdviceJob)
        .where(
            AdviceJob.organization_id == m.organization_id,
            AdviceJob.member_id == m.id,
            AdviceJob.created_at < now() - TTL,
            AdviceJob.state != "expired",
        )
        .values(data={}, state="expired")
    )
    job = AdviceJob(
        organization_id=m.organization_id, member_id=m.id, kind=body.kind, state="preview", data=event
    )
    s.add(job)
    s.commit()
    return {"id": job.id, "context": context}


@router.post("/{jid}/confirm", status_code=202)
def confirm(jid: UUID, body: Confirm, s: DB, m: Actor):
    check(body.confirm_bedrock, "Confirm Bedrock analysis", 409)
    job = owned(s, m, jid, True)
    if job.state == "preview":
        job.state = "queued"
        log(s, m, "bedrock-request", kind=job.kind)
        s.commit()
        try:
            workflow.enqueue(env("ANALYSIS_QUEUE_URL"), "advice:" + job.id)
        except Exception:  # noqa: BLE001 - 佇列例外只撤回尚未領取的工作
            process_advice(job.id, cancel=True)
            raise HTTPException(503, "Analysis unavailable") from None
    return {"id": job.id, "state": job.state}


@router.get("/{jid}")
def status(jid: UUID, s: DB, m: Actor):
    job = owned(s, m, jid)
    return {"state": job.state, "result": job.data if job.state == "done" else None}


def extract(response, kind):
    message = response["output"]["message"]
    if message["role"] != "assistant" or response["stopReason"] != "tool_use":
        raise ValueError
    (tool,) = [x["toolUse"] for x in message["content"] if "toolUse" in x]
    data = tool["input"]
    required = (
        {"zh", "en"}
        if kind == "weekly"
        else ({"title", "steps", "expected", "preconditions"} if kind == "tests" else {"text"})
    )
    if (
        tool["name"] != "emit_project_advice"
        or not isinstance(data, dict)
        or set(data) != required
        or not all(isinstance(x, str) and 0 < len(x.strip()) <= 8000 for x in data.values())
    ):
        raise ValueError
    if kind == "tests" and (len(data["title"]) > 200 or any(len(x) > 6000 for x in data.values())):
        raise ValueError
    return data


def process_advice(jid, cancel=False):
    with Session() as s:
        job = s.scalar(select(AdviceJob).where(AdviceJob.id == jid).with_for_update())
        if not job or job.state != "queued":
            return
        m = s.get(Member, job.member_id)
        event, job.data = job.data, {}
        if (
            cancel
            or not m
            or m.organization_id != job.organization_id
            or not allowed(s, m)
            or not env("QUEUE_ARN")
            or not nova.bridge()
            or job.created_at < now() - TTL
        ):
            job.state = "failed"
            s.commit()
            return
        job.state = "running"
        s.commit()
        try:
            response = nova.call_bridge(json.dumps(event, ensure_ascii=False).encode())
            job.data = extract(response, job.kind)
            job.state = "done"
            usage = response.get("usage", {})
            log(
                s,
                m,
                "bedrock-result",
                kind=job.kind,
                input_tokens=usage.get("inputTokens"),
                output_tokens=usage.get("outputTokens"),
            )
        except Exception:  # noqa: BLE001 - 不記錄模型內容，重送的訊息不得再次推論。
            job.state, job.data = "failed", {}
            log(s, m, "bedrock-failed", kind=job.kind)
        s.commit()
