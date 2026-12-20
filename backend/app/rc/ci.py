import json
from hashlib import sha256
from typing import Literal
from uuid import UUID

from defusedxml import ElementTree as ET
from defusedxml.common import DefusedXmlException
from fastapi import APIRouter, HTTPException
from pydantic import AwareDatetime, Field

from ..auth import DB, Actor, check, log
from ..db import now
from ..requests import scoped
from .common import Target, Tester, Text, add, get, public, ratio, utc, version
from .models import Link, Repo, Report

router = APIRouter()


def parse(fmt, raw):
    check(len(raw.encode()) <= 524288, "Report too large", 413)
    cases = []

    def item(title, result, duration):
        check(
            isinstance(title, str)
            and 0 < len(title) <= 500
            and result in ("Passed", "Failed", "Skipped")
            and 0 <= duration < 1e9
            and len(cases) < 5000,
            "Invalid report",
            422,
        )
        cases.append({"name": title, "status": result, "seconds": round(duration, 3)})

    if fmt == "playwright":
        data = json.loads(raw)

        def unpack(suites, depth=0):
            if depth > 24:
                raise ValueError()
            for suite in suites:
                for spec in suite.get("specs", []):
                    for test in spec["tests"]:
                        result = test["results"][-1]
                        item(
                            spec["title"],
                            {
                                "passed": "Passed",
                                "failed": "Failed",
                                "timedOut": "Failed",
                                "interrupted": "Failed",
                                "skipped": "Skipped",
                            }[result["status"]],
                            float(result["duration"]) / 1000,
                        )
                unpack(suite.get("suites", []), depth + 1)

        unpack(data["suites"])
    else:
        root = ET.fromstring(raw, forbid_dtd=True, forbid_entities=True, forbid_external=True)
        check(root.tag in {"testsuite", "testsuites"}, "Invalid report", 422)
        for case in root.iter("testcase"):
            tags = {x.tag for x in case}
            item(
                case.attrib["name"],
                "Failed"
                if tags & {"failure", "error"}
                else "Skipped"
                if "skipped" in tags
                else "Passed",
                float(case.get("time", "0")),
            )
    check(cases, "No test cases", 422)
    return {
        "cases": cases,
        "total": len(cases),
        "passed": sum(x["status"] == "Passed" for x in cases),
        "failed": sum(x["status"] == "Failed" for x in cases),
    }


class Import(Target):
    repo_id: UUID
    sha: str = Field(pattern="^[a-f0-9]{40}$")
    format: Literal["pytest", "junit", "playwright"]
    source: Text
    environment: Text
    executed: AwareDatetime
    content: str = Field(max_length=524288)


@router.post("/ci/reports")
def ingest(body: Import, s: DB, m: Tester):
    r, v = version(s, m, body.requirement_id, body.version_id, True)
    repo = get(s, m, Repo, body.repo_id)
    check(repo.scope == "managed" and repo.enabled)
    check(
        s.scalar(
            scoped(Link, m).where(
                Link.repo_id == repo.id,
                Link.version_id == v.id,
                Link.sha == body.sha,
                Link.state == "Confirmed",
            )
        ),
        "Confirm the commit first",
        409,
    )
    check(utc(body.executed) <= now(), "Invalid execution time", 422)
    try:
        data = parse(body.format, body.content)
    except (
        DefusedXmlException,
        ET.ParseError,
        ValueError,
        KeyError,
        TypeError,
        AttributeError,
        IndexError,
        RecursionError,
        OverflowError,
    ):
        raise HTTPException(422, "Invalid report") from None
    digest = sha256(
        json.dumps([v.id, repo.id, body.sha, body.environment, body.content]).encode()
    ).hexdigest()
    item = s.scalar(scoped(Report, m).where(Report.digest == digest))
    if not item:
        item = add(
            s,
            m,
            Report,
            version_id=v.id,
            repo_id=repo.id,
            digest=digest,
            source=body.format + " · " + body.source,
            environment=body.environment,
            executed=utc(body.executed),
            sha=body.sha,
            data=data,
        )
        log(s, m, "report-import", r, report=item.id)
        s.commit()
    return public(item, "source", "sha", "data", "executed")


def dashboard(s, m, scope="managed"):
    repos = s.scalars(scoped(Repo, m).where(Repo.scope == scope)).all()
    rows = [
        dict(x, repo=r.name, mode=r.mode, repo_id=r.id) for r in repos for x in r.data.get("runs", [])
    ]
    rows.sort(key=lambda x: x["started"], reverse=True)
    reports = s.scalars(
        scoped(Report, m)
        .where(Report.repo_id.in_([r.id for r in repos]))
        .order_by(Report.executed.desc())
    ).all()
    builds = [
        j["result"]
        for x in rows
        for j in x["jobs"]
        if "build" in j["name"].lower() and j["result"] in ("failure", "success")
    ]
    tests = [
        j["result"]
        for x in rows
        for j in x["jobs"]
        if "test" in j["name"].lower() and j["result"] in ("failure", "success")
    ]
    return {
        "runs": rows,
        "build": ratio(builds.count("success"), len(builds)),
        "tests": ratio(tests.count("success"), len(tests)),
        "imported": ratio(
            sum(x.data["passed"] for x in reports),
            sum(x.data["passed"] + x.data["failed"] for x in reports),
        ),
        "reports": [
            public(x, "repo_id", "version_id", "executed", "source", "data", "environment", "sha")
            for x in reports
        ],
    }


@router.get("/ci")
def index(s: DB, m: Actor, scope: Literal["managed", "internal"] = "managed"):
    return dashboard(s, m, scope)
