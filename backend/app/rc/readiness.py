"""專案層級發布政策，供總覽、品質頁與實際記錄發布共用。"""

from ..db import env
from .common import utc

FAILURES = {"failure", "timed_out", "cancelled", "action_required", "startup_failure", "stale"}


def ci_evidence(repo, sha, cutoff):
    """同一工作流程只取最新一次執行和重跑。不可回退至其他版本。"""
    latest = {}
    for run in repo.data.get("runs", []):
        if run.get("sha") != sha:
            continue
        key = run.get("workflow_id") or run.get("name")
        rank = (run.get("id") or 0, run.get("attempt") or 0)
        if key not in latest or rank > latest[key][0]:
            latest[key] = rank, run
        elif rank == latest[key][0] and run != latest[key][1]:
            return ["unknown"]
    results = []
    names = set()
    for (run_id, attempt), run in latest.values():
        names.add(run.get("name"))
        result = run.get("result")
        jobs = [job.get("result") for job in run.get("jobs", [])]
        try:
            started = utc(run.get("started"))
        except (ValueError, TypeError, AttributeError):
            started = None
        if result in FAILURES or any(x in FAILURES for x in jobs):
            results.append("failure")
        elif run.get("status") != "completed":
            results.append("pending")
        elif not started or started < cutoff:
            results.append("expired")
        elif (
            not run_id
            or not attempt
            or not run.get("name")
            or result != "success"
            or not jobs
            or any(x != "success" for x in jobs)
            or run.get("partial_jobs")
        ):
            results.append("unknown")
        else:
            results.append("success")
    # 正式儲存庫須明列必要流程，不能以有限頁面的單筆成功推斷其他流程也通過。
    if repo.mode == "Live":
        required = {x.strip() for x in env("GITHUB_REQUIRED_WORKFLOWS", "").split(",") if x.strip()}
        if not required or required - names:
            results.append("missing_policy" if not required else "missing")
    return results or ["missing"]


def evaluate(rows, tasks, plan, owner):
    checks = []

    def add(key, issue=None, row=None, blocked=False, task=None):
        checks.append(
            {
                "key": key,
                "state": ("blocked" if blocked else "pending") if issue else "ready",
                "reason": issue,
                "rid": row["rid"] if row else None,
                "task_id": task.id if task else None,
            }
        )

    def evidence(key, failures, waiting):
        for gap in (*failures, *waiting):
            row = next((x for x in rows if gap in x["gaps"]), None)
            if row:
                add(key, gap, row, gap in failures)
                return
        add(key, None if rows else "no_scope")

    unapproved = next((x for x in rows if not x["approved"]), None)
    add(
        "scope",
        "approval" if unapproved else None if rows else "no_scope",
        unapproved,
        bool(unapproved and unapproved["status"] == "Rejected"),
    )
    open_work = [x for x in tasks if x.status != "done"]
    if open_work:
        task = next((x for x in open_work if x.status == "blocked"), open_work[0])
        add(
            "development",
            "task_blocked" if task.status == "blocked" else "task_open",
            blocked=task.status == "blocked",
            task=task,
        )
    else:
        evidence("development", ["sync_error"], ["unlinked_jira", "jira_incomplete", "jira_stale"])
    evidence(
        "ci",
        ["ci_failed", "github_sync_error"],
        ["missing_code", "github_stale", "ci_expired", "ci_policy", "ci_unverified"],
    )
    evidence(
        "tests", ["failed", "report_failed"], ["missing_criteria", "missing_case", "stale", "incomplete"]
    )
    for phase in ("sit", "uat"):
        rejected = next((x for x in rows if x[phase] == "Rejected"), None)
        if rejected:
            add(phase, phase + "_rejected", rejected, True)
        else:
            evidence(phase, [], [phase] + (["acceptance_pending"] if phase == "uat" else []))
    evidence("defects", ["defect"], [])
    pending_change = next(
        (x for x in rows if x.get("revised") and (x["gaps"] or not x["approved"])), None
    )
    if pending_change:
        add("change", "revalidate", pending_change)
    else:
        evidence("change", [], ["revalidate"])
    add("owner", None if owner else "owner")
    add("rollback", None if plan and plan.rollback_confirmed else "rollback")
    # 新增追溯缺口時也必須預設拒絕，避免兩個檢查入口不同步。
    if all(x["state"] == "ready" for x in checks):
        remaining = next((x for x in rows if x["gaps"]), None)
        if remaining:
            add("evidence", "gap", remaining)
    if not rows:
        checks = [x for x in checks if x["key"] == "scope" or x["reason"] != "no_scope"]
    checks.sort(key=lambda x: ("blocked", "pending", "ready").index(x["state"]))
    state = checks[0]["state"]
    return {"state": state, "ready": state == "ready", "checks": checks}
