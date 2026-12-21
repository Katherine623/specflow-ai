"""私人展示只允許由全新記憶體資料庫產生。只匯出展示必要的合成欄位。"""

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def generate():
    sys.path.insert(0, str(ROOT / "backend"))
    os.environ.update(
        APP_ENV="development",
        DATABASE_URL="sqlite:///:memory:",
        DEMO_LOGIN="true",
        AI_MODE="mock",
        JIRA_MODE="mock",
        PYTHON_DOTENV_DISABLED="1",
        JIRA_TIMEZONE="Asia/Taipei",
    )
    for k in (
        "DB_PASSWORD_FILE",
        "ADMIN_TOKEN",
        "SPECFLOW_LAMBDA",
        "ANALYSIS_QUEUE_URL",
    ):
        os.environ.pop(k, None)
    from app import auth, db
    from app.rc import briefing, tpm, work, workspace
    from app.requests import current
    from sqlalchemy import select

    if str(db.engine.url) != "sqlite:///:memory:" or not db.DEMO:
        raise RuntimeError("Isolated demo storage required")
    db.Base.metadata.create_all(db.engine)
    with db.Session() as s:
        auth.bootstrap(s)
        pm = s.scalar(
            select(db.Member)
            .join(db.Org)
            .where(db.Org.slug == "a", db.Member.demo.is_(True), db.Member.role == "PM")
        )
        rid = tpm.showcase(s, pm)["id"]
        for code, name in [("uat", "營運報表下載"), ("failure", "財務匯出服務")]:
            doc = workspace.scenario(code, s, pm)
            r = s.get(db.Requirement, doc["id"])
            s.get(db.Project, r.project_id).name = name
        s.commit()
        data = briefing.summarize(s, pm)
        week = briefing.weekly(s, pm)
        workdata = work.tasks(s, pm)
        people = {x["id"]: x["name"] for x in workdata["members"]}
        requests = []
        for x in data["items"]:
            r = s.get(db.Requirement, x["id"])
            result = current(s, r).result
            entry = {
                k: x[k]
                for k in (
                    "number",
                    "title",
                    "project",
                    "owner",
                    "late",
                    "confirm",
                    "accept",
                    "progress",
                    "risk",
                    "jira",
                    "jira_status",
                    "status",
                    "due",
                    "action",
                    "alerts",
                    "finished",
                    "units",
                    "uat",
                )
            }
            entry.update(
                original=r.original,
                priority=r.priority,
                questions=[
                    q["content"]
                    for q in result["questions"]
                    if q["priority"] == "Blocking"
                ],
                checks=[q["content"] for q in result["criteria"]],
                risks=[
                    {"issue": q["content"], "mitigation": q["mitigation"]}
                    for q in result["risks"]
                ],
                tasks=[
                    {
                        "title": w["title"],
                        "owner": people[w["assignee_id"]],
                        "due": w["due"],
                        "blocked": bool(w["requires"]),
                        "status": w["status"],
                    }
                    for w in workdata["tasks"]
                    if w["requirement_id"] == r.id
                ],
            )
            if r.id == rid:
                proposal = "代理主管也能下載，但權限只有七天。"
                report = tpm.change_analysis(s, pm, r, current(s, r), proposal)
                entry["proposal"] = proposal
                entry["signals"] = report["signals"]
                entry["target"] = r.delivery
            requests.append(entry)
        if len(requests) != 3 or not any(x.get("signals") for x in requests):
            raise RuntimeError("Unexpected portfolio seed")
        return {
            "date": data["today"],
            "records": requests,
            "weekly": {"zh": week["zh"], "en": week["en"]},
        }


if __name__ == "__main__":
    content = json.dumps(generate(), ensure_ascii=False, indent=2, default=str) + "\n"
    dest = ROOT / "backend/app/presentation.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(content, encoding="utf-8")
