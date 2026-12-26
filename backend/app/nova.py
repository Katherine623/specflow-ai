"""私人站送至東京 Lambda 的最小輸入與 Nova 草稿轉換。"""

import json
import re

from .db import env

MODEL = "amazon.nova-lite-v1:0"
PROMPT = "nova-v2"
CATEGORIES = ("normal", "exception", "permission", "boundary", "validation")


def enabled(org, member):
    from . import delivery_bridge

    private_owner = delivery_bridge.owner(org.slug, member)
    if not (
        (
            private_owner
            or (member.demo and member.role in ("PM", "Admin") and org.slug in ("a", "workday"))
        )
        and member.organization_id == org.id
        and env("APP_ENV") == "private_demo"
        and env("SPECFLOW_LAMBDA") == "1"
        and env("AWS_REGION") == "ap-northeast-1"
        and env("OWNER_BEDROCK_ENABLED") == "true"
        and env("BEDROCK_MODEL_ID") == MODEL
        and (env("JIRA_MODE") == "mock" or delivery_bridge.enabled())
    ):
        return False
    return bool(
        (env("OWNER_SECRET_ARN") and env("SITE_ENABLED") == "true" and env("ANALYSIS_QUEUE_URL"))
        or (env("QUEUE_ARN") and bridge())
    )


def bridge():
    target = env("BEDROCK_BRIDGE_ARN", "")
    if re.fullmatch(
        r"arn:aws:lambda:ap-northeast-1:\d{12}:function:specflow-showcase-bedrock-Model-[\w-]+",
        target,
    ):
        return target
    return None


def payload(inputs):
    data = {"original": inputs["original"], "answers": inputs.get("answers", {})}
    return json.dumps(data, ensure_ascii=False).encode()


def invoke(inputs):
    return call_bridge(payload(inputs))


def call_bridge(data):
    import boto3
    from botocore.config import Config

    from .ai import AnalysisError

    if not bridge():
        raise AnalysisError("provider_disabled", "Private analysis unavailable")
    client = boto3.client(
        "lambda",
        region_name="ap-northeast-1",
        config=Config(
            use_dualstack_endpoint=True,
            connect_timeout=4,
            read_timeout=120,
            retries={"total_max_attempts": 1},
        ),
    )
    response = client.invoke(FunctionName=bridge(), InvocationType="RequestResponse", Payload=data)
    if response.get("FunctionError") or response["StatusCode"] != 200:
        raise AnalysisError("provider_unavailable", "Invalid inference response")
    result = json.loads(response["Payload"].read())
    if not isinstance(result, dict) or result.get("error"):
        raise AnalysisError("provider_unavailable", "Inference unavailable")
    return result


def convert(data, inputs):
    """模型提供內容和逐字引文，後端負責編號、審查狀態與追溯關聯。"""
    from .ai import MAX_TEXT, AnalysisError, Result, validate

    def strings(obj, keys):
        if not isinstance(obj, dict) or not all(
            isinstance(obj.get(k), str) and obj[k].strip() for k in keys.split()
        ):
            raise AnalysisError("output_schema", "Incomplete analysis")

    strings(data, "summary objective role goal benefit priority_reason issue_summary priority")
    for key in ("features", "risks", "questions", "impact", "nonfunctional"):
        if not isinstance(data.get(key), list) or (not data[key] and key != "questions"):
            raise AnalysisError("output_schema", "Missing analysis section")
    features = data["features"]
    for feature in features:
        strings(feature, "requirement evidence")
        for category in CATEGORIES:
            if isinstance(feature.get(category), dict):
                strings(feature[category], "given when then")
            else:
                strings(feature, category)
    # 引文取逐字片段的開頭，維持可追溯且不超過欄位上限。
    anchor = features[0]["evidence"][:MAX_TEXT]

    def item(code, text, kind="proposed", ref=anchor, **extra):
        return dict(
            id=code,
            content=text,
            classification=kind,
            source_reference=ref,
            review_status="pending",
            **extra,
        )

    def section(key, prefix, kind, **extra):
        return [item(f"{prefix}-{i}", text, kind, **extra) for i, text in enumerate(data[key], 1)]

    functional, criteria, risks = [], [], []
    for i, feature in enumerate(features, 1):
        code = f"FR-{i:03}"
        ref = feature["evidence"][:MAX_TEXT]
        functional.append(item(code, feature["requirement"], "inferred", ref))
        for cat in CATEGORIES:
            value = feature[cat]
            if isinstance(value, dict):
                value = "Given {given} When {when} Then {then}".format(**value)
            criteria.append(item(f"AC-{len(criteria) + 1:03}", value, ref=ref, fr_id=code, category=cat))
    for i, risk in enumerate(data["risks"], 1):
        strings(risk, "description mitigation owner probability impact level")
        risks.append(
            item(
                f"RISK-{i}",
                risk["description"],
                "inferred",
                **{k: risk[k] for k in ("probability", "impact", "level", "mitigation", "owner")},
            )
        )
    story = f"As a {data['role']} I want to {data['goal']} So that {data['benefit']}"
    draft = Result(
        summary=item("SUM", data["summary"], "inferred"),
        objective=item("OBJ", data["objective"], "inferred"),
        story=item("US", story),
        functional=functional,
        nonfunctional=section("nonfunctional", "NFR", "proposed"),
        missing=section("questions", "MISS", "unknown"),
        questions=section("questions", "Q", "unknown", priority="Blocking", answer=""),
        impact=section("impact", "IMP", "inferred"),
        criteria=criteria,
        risks=risks,
        priority=item("PRI", data["priority_reason"], value=data["priority"]),
        jira=item(
            "JIRA",
            data["summary"],
            summary=data["issue_summary"],
            issue_type="Task",
            labels=["specflow"],
        ),
    )
    return validate(draft, inputs)
