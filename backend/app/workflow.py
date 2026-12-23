from datetime import timedelta
from time import perf_counter
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, HTTPException, Response
from fastapi.encoders import jsonable_encoder
from pydantic import Field, ValidationError
from sqlalchemy import select

from . import ai, nova
from .auth import DB, Actor, Editor, check, log
from .db import (
    DEMO,
    Analysis,
    AnalysisJob,
    Approval,
    Audit,
    Member,
    Requirement,
    Session,
    Usage,
    Version,
    env,
    now,
)
from .requests import Rev, current, editable, find, info, modes, record, scoped

router = APIRouter()


@router.get("/examples")
def examples(m: Actor):
    return ai.examples()


class Analyze(Rev):
    answers: dict[str, str] = Field(default_factory=dict)
    simulate_failure: bool = False
    confirm_bedrock: bool = False


@router.post("/requirements/{rid}/analyze")
def analyze(rid: UUID, body: Analyze, s: DB, m: Editor, response: Response, tasks: BackgroundTasks):
    r = find(s, m, rid, body.revision)
    editable(r)
    v = current(s, r)
    prev = s.get(Analysis, v.analysis_id) if v.analysis_id else None
    answers = dict(prev.inputs.get("answers", {})) if prev else {}
    resolved = list(prev.inputs.get("resolved_ids", [])) if prev else []
    for q in (v.result or {}).get("questions", []):
        value = body.answers.get(q["id"], q["answer"]).strip()
        check(len(value) <= 4000, "Answer too long", 422)
        if value:
            answers[q["content"]] = value
            resolved.append(q["id"])
    mode = modes(s, m)["ai"]
    check(mode != "Disabled", "AI 尚未啟用，請設定 OpenAI 或 Amazon Bedrock。", 503)
    private_model = mode == "Bedrock" and env("APP_ENV") == "private_demo"
    if private_model or body.confirm_bedrock:
        check(
            private_model and body.confirm_bedrock and not body.simulate_failure,
            "Confirm Bedrock analysis",
            409,
        )
    provider = ai.provider(mode)
    inputs = {**v.snapshot, "answers": answers}
    if private_model:
        check(len(nova.payload(inputs)) <= 120000, "Bedrock input too long", 422)
    if mode == "Mock":
        inputs["resolved_ids"] = resolved
    a = Analysis(
        organization_id=m.organization_id,
        requirement_id=r.id,
        provider=mode,
        model=provider.model,
        prompt_version=nova.PROMPT if private_model else getattr(provider, "prompt_version", ai.PROMPT),
        inputs=inputs,
    )
    s.add(a)
    previous = r.status
    r.status = "Analyzing"
    r.error = None
    # previous 供 /recover 在沒有背景工作紀錄時恢復原狀態。
    log(s, m, "analyzing", r, mode=mode, previous=previous)
    queue = env("ANALYSIS_QUEUE_URL")
    local = DEMO and env("LOCAL_ASYNC_ANALYSIS") == "true"
    if queue or local:
        s.flush()
        job = AnalysisJob(
            organization_id=m.organization_id,
            member_id=m.id,
            analysis_id=a.id,
            previous_status=previous,
            revision=r.revision,
        )
        s.add(job)
        s.flush()
        job_id = job.id
        snapshot = jsonable_encoder(info(s, m, r))
        s.commit()
        if local:
            tasks.add_task(process_job, job_id, body.simulate_failure)
        else:
            try:
                enqueue(queue, job_id)
            except Exception:  # noqa: BLE001 - 任何佇列例外均須回復需求
                # 傳輸結果不明時，只撤回尚未被領取的工作。
                process_job(job_id, cancel=True)
                raise HTTPException(503, "Analysis unavailable. Refresh before retrying.") from None
        response.status_code = 202
        return snapshot
    s.commit()
    finish(s, m, r, a, previous, provider, DEMO and body.simulate_failure)
    return info(s, m, r)


def enqueue(queue, job_id):
    import boto3
    from botocore.config import Config

    boto3.client(
        "sqs",
        config=Config(
            use_dualstack_endpoint=True,
            connect_timeout=2,
            read_timeout=3,
            retries={"total_max_attempts": 2},
        ),
    ).send_message(QueueUrl=queue, MessageBody=job_id)


def process_job(job_id, simulate=False, cancel=False):
    with Session() as s:
        job = s.scalar(select(AnalysisJob).where(AnalysisJob.id == job_id).with_for_update())
        if not job or job.state != "queued":
            return
        oid = job.organization_id
        a = s.scalar(
            select(Analysis).where(Analysis.id == job.analysis_id, Analysis.organization_id == oid)
        )
        m = s.scalar(select(Member).where(Member.id == job.member_id, Member.organization_id == oid))
        if not a or not m:
            raise ValueError("Invalid job membership")
        r = s.scalar(
            select(Requirement)
            .where(Requirement.id == a.requirement_id, Requirement.organization_id == oid)
            .with_for_update()
        )
        if not r or r.status != "Analyzing" or r.revision != job.revision:
            job.state = "obsolete"
            s.commit()
            return
        invalid_prompt = (
            a.provider == "Bedrock"
            and env("APP_ENV") == "private_demo"
            and (a.model != nova.MODEL or a.prompt_version != nova.PROMPT or not nova.bridge())
        )
        if cancel or invalid_prompt or m.role not in {"Admin", "PM"} or modes(s, m)["ai"] != a.provider:
            job.state = "cancelled"
            a.error = "cancelled"
            r.status = job.previous_status
            r.error = "Analysis failed. Original saved."
            log(s, m, "analysis-failed", r, error=a.error)
            s.commit()
            return
        # 呼叫供應商之前先提交領取狀態，避免重送造成二次付費。
        provider = ai.provider(a.provider)
        previous, revision = job.previous_status, job.revision
        job.state = "running"
        s.commit()
        finish(s, m, r, a, previous, provider, simulate, job, revision)


def finish(s, m, r, a, previous, provider, simulate, job=None, revision=None):
    """呼叫供應商並套用結果。原始輸出、錯誤代號與用量先提交，再驗證與更新需求。"""
    rid = r.id
    revision = revision or r.revision
    started = perf_counter()
    result = None
    provider.trace = {}
    try:
        if DEMO and simulate and a.provider == "Mock":
            raise ai.AnalysisError("provider_unavailable", "Provider unavailable")
        result, *_ = provider.generate(a.inputs)
    except Exception as exc:  # noqa: BLE001 - 第三方 Provider 錯誤需保留原文與回復狀態
        a.error = ai.error_code(exc)
    trace = getattr(provider, "trace", None) or {}
    if trace.get("raw") is not None:
        a.raw = trace["raw"]
    if trace.get("model"):
        a.model = str(trace["model"])[:200]
    s.add(
        Usage(
            organization_id=m.organization_id,
            analysis_id=a.id,
            latency_ms=int((perf_counter() - started) * 1000),
            input_tokens=trace.get("input_tokens"),
            output_tokens=trace.get("output_tokens"),
        )
    )
    s.commit()
    if result is not None and not a.error:
        try:
            ai.validate(ai.strip_reserved_labels(result), a.inputs)
        except Exception as exc:  # noqa: BLE001 - 驗證失敗只保存固定代號
            a.error = ai.error_code(exc)
    # 鎖定順序與 process_job、recover 相同：先工作、後需求。
    if job:
        job = s.scalar(
            select(AnalysisJob)
            .where(AnalysisJob.id == job.id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
    r = s.scalar(
        select(Requirement)
        .where(Requirement.id == rid, Requirement.organization_id == m.organization_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if r is None or r.revision != revision or r.status != "Analyzing":
        # 需求已被恢復或修改：保留這次分析與用量，但不覆蓋目前版本。
        a.error = a.error or "superseded"
        if job:
            job.state = "obsolete"
        if r is not None:
            log(s, m, "analysis-superseded", r, error=a.error)
        s.commit()
        if job is None:
            raise HTTPException(409, "Conflict. Please refresh.")
        return
    if a.error:
        r.status = previous
        r.error = "Analysis failed. Original saved."
        log(s, m, "analysis-failed", r, error=a.error)
    else:
        if a.raw is None:
            a.raw = result.model_dump()
        r.status = (
            "Pending Clarification"
            if any(q.priority == "Blocking" for q in result.questions)
            else "Pending Review"
        )
        r.priority = result.priority.value
        record(s, m, r, "analysis", result.model_dump(), a.id)
    if job:
        job.state = "failed" if a.error else "done"
    s.commit()


RESTORABLE = {
    "Draft",
    "Pending Clarification",
    "Pending Review",
    "Approved",
    "Rejected",
    "Jira Created",
    "Jira Failed",
}


@router.post("/requirements/{rid}/recover")
def recover(rid: UUID, body: Rev, s: DB, m: Editor):
    a = s.scalar(
        scoped(Analysis, m)
        .where(Analysis.requirement_id == str(rid))
        .order_by(Analysis.created_at.desc())
        .limit(1)
    )
    job = a and s.scalar(scoped(AnalysisJob, m).where(AnalysisJob.analysis_id == a.id).with_for_update())
    r = find(s, m, rid, body.revision)
    check(
        r.status == "Analyzing" and now() - r.updated_at > timedelta(minutes=5),
        "Operation still running",
        409,
    )
    if job:
        previous = job.previous_status
        if job.state in ("queued", "running"):
            # 撤回工作：尚未領取者不再呼叫供應商；執行中者完成後只保存紀錄，不套用結果。
            job.state = "obsolete"
    else:
        started = s.scalar(
            scoped(Audit, m)
            .where(Audit.requirement_id == r.id, Audit.action == "analyzing")
            .order_by(Audit.created_at.desc())
            .limit(1)
        )
        previous = (started.details or {}).get("previous") if started else None
    if a and a.raw is None and a.error is None:
        a.error = "cancelled"
    r.status = previous if previous in RESTORABLE else "Draft"
    log(s, m, "reset-analysis", r, status=r.status)
    s.commit()
    return info(s, m, r)


class Save(Rev):
    # 長度上限只套用於審核者改動的欄位，因此在端點內解析，而非交由框架全部檢查。
    result: dict


@router.patch("/requirements/{rid}/review")
def review(rid: UUID, body: Save, s: DB, m: Editor):
    try:
        result = ai.Result.model_validate(body.result, context={"stored": True})
    except ValidationError as e:
        error = e.errors()[0]
        raise HTTPException(
            422, ".".join(map(str, ("result", *error["loc"]))) + " " + error["msg"]
        ) from None
    # 先在不鎖定的情況下完成全部驗證，最後才鎖定需求並核對版本。
    r = find(s, m, rid)
    check(body.revision == r.revision, "Conflict. Please refresh.", 409)
    editable(r)
    v = current(s, r)
    check(v.result, "Analysis required", 409)
    a = s.get(Analysis, v.analysis_id)
    stored = ai.Result.model_validate(v.result, context={"stored": True})
    old = list(ai.items(stored))
    new = list(ai.items(result))
    check(len(old) == len(new), "Regenerate to change structure", 422)
    for (key, prev), (section, x) in zip(old, new, strict=True):
        fixed = ["id", "classification", "source_reference", "priority", "category", "fr_id"]
        check(
            key == section and all(getattr(prev, k, None) == getattr(x, k, None) for k in fixed),
            "Evidence or scope changed",
            422,
        )
        x.review_status = prev.review_status
        if x != prev:
            x.review_status = "edited"
    try:
        ai.check_edits(stored, result)
        ai.validate(result, a.inputs, False)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    r = find(s, m, rid, body.revision)
    editable(r)
    check(current(s, r).id == v.id, "Conflict. Please refresh.", 409)
    if v.result != result.model_dump() or r.status == "Rejected":
        r.priority = result.priority.value
        r.status = (
            "Pending Clarification"
            if any(q.priority == "Blocking" for q in result.questions)
            else "Pending Review"
        )
        record(s, m, r, "edit", result.model_dump(), a.id)
    s.commit()
    return info(s, m, r)


def decision(s, m, r, v, approve, at=None):
    a = s.get(Analysis, v.analysis_id)
    # 以分析產生的第一個版本為基準判斷人工是否修訂；raw 保存的是供應商原始輸出。
    drafted = s.scalar(
        select(Version.result)
        .where(
            Version.analysis_id == a.id,
            Version.organization_id == r.organization_id,
            Version.action == "analysis",
        )
        .order_by(Version.number)
        .limit(1)
    )
    r.status = "Approved" if approve else "Rejected"
    s.add(
        Approval(
            organization_id=m.organization_id,
            user_id=m.user_id,
            version_id=v.id,
            decision=r.status,
            review_seconds=max(0, int(((at or now()) - a.created_at).total_seconds())),
            edited=(drafted if drafted is not None else a.raw) != v.result,
            created_at=at or now(),
        )
    )
    log(s, m, r.status, r, version=v.number)


@router.post("/requirements/{rid}/decision")
def decide(rid: UUID, body: Rev, s: DB, m: Editor, approve: bool):
    r = find(s, m, rid, body.revision)
    v = current(s, r)
    check(
        r.status == "Pending Review" or (not approve and r.status == "Pending Clarification"),
        "Not ready for review",
        409,
    )
    check(
        not approve or not any(q["priority"] == "Blocking" for q in v.result["questions"]),
        "Blocking questions",
        409,
    )
    decision(s, m, r, v, approve)
    s.commit()
    return info(s, m, r)
