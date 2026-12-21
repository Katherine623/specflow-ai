"""私用站維護工具。僅授權的管理員可執行，GitHub 部署角色不具備相關權限。"""

import argparse
import hashlib
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

from deploy import HANDLERS, Site, digest, download, ensure, schema

ROOT = Path(__file__).resolve().parents[1]
PREVIOUS = "7d2b4c3a1e90"
TARGET = "8ea13df409ce"
ADDITION = "migrations/versions/8ea13df409ce_task_forecast.py"
REVIEWED = "70ad2c1f97f5b9c0781d460c996294e95161afc8845ba6e6e2f2a9a3857f895c"


def verify_change(previous, candidate):
    old, new = schema(previous), schema(candidate)
    ensure(
        hashlib.sha256(new["migrations/env.py"]).hexdigest()
        == "2c8131f630a2c2bfe2e374a1be058e397132736bb248afa6eeaf262df20e8ff4",
        "交易設定不符",
    )
    ensure(set(new) - set(old) == {ADDITION}, "新增的遷移不在本次核准範圍")
    ensure(hashlib.sha256(new[ADDITION]).hexdigest() == REVIEWED, "核准內容已變動")
    for key, body in old.items():
        if key != "migrations/env.py":
            ensure(new.get(key) == body, "既有遷移遭修改")
    return True


def invoke(client, name, payload):
    result = client.invoke(FunctionName=name, Payload=json.dumps(payload).encode())
    ensure(
        result.get("StatusCode") == 200 and not result.get("FunctionError"),
        "遷移函式執行失敗",
    )
    return json.loads(result["Payload"].read())


def main():
    import boto3
    from botocore.config import Config

    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["prepare", "apply"])
    parser.add_argument("--sha256", required=True)
    args = parser.parse_args()
    local = ROOT / ".local"
    candidate = (local / "serverless/lambda.zip").read_bytes()
    ensure(hashlib.sha256(candidate).hexdigest() == args.sha256.lower(), "套件雜湊不符")
    config = json.loads((local / "owner-site.json").read_text(encoding="utf-8-sig"))
    session = boto3.Session(profile_name="default", region_name="ap-northeast-1")
    account = session.client("sts").get_caller_identity()["Account"]
    suffix = str(config["AccountSuffix"])
    ensure(
        len(suffix) == 4 and suffix.isdigit() and account.endswith(suffix),
        "AWS 帳號不符",
    )
    cf = session.client("cloudformation")
    name = "specflow-showcase"
    stack = cf.describe_stacks(StackName=name)["Stacks"][0]
    out = {v["OutputKey"]: v["OutputValue"] for v in stack["Outputs"]}
    params = {v["ParameterKey"]: v["ParameterValue"] for v in stack["Parameters"]}
    ensure(
        stack["StackStatus"] in {"CREATE_COMPLETE", "UPDATE_COMPLETE"}
        and out["SiteUrl"] == config["SiteUrl"]
        and all(
            params[k] == "true"
            for k in ("DemoWorkspace", "EnableSite", "ExpressDatabase")
        )
        and params["EnableSchedule"] == "false",
        "站台不符",
    )
    resources = {
        v["LogicalResourceId"]: v["PhysicalResourceId"]
        for v in cf.list_stack_resources(StackName=name)["StackResourceSummaries"]
    }
    database = session.client("rds").describe_db_clusters(
        DBClusterIdentifier=resources["Database"]
    )["DBClusters"][0]
    ensure(
        database["Status"] == "available"
        and database["BackupRetentionPeriod"] > 0
        and database.get("LatestRestorableTime")
        and database["Engine"] == "aurora-postgresql",
        "無法確認 Aurora 還原點",
    )
    print("可還原時間", database["LatestRestorableTime"].isoformat(), flush=True)
    client = session.client(
        "lambda", config=Config(read_timeout=315, retries={"total_max_attempts": 1})
    )
    site = Site(
        {
            "functions": resources,
            "bucket": out["AssetsBucket"],
            "distribution": out["DistributionId"],
        },
        client,
        session.client("s3"),
        None,
    )
    migration = out["MigrationFunction"]
    ensure(resources["Migrate"] == migration, "遷移目標不符")
    meta = site.state("Migrate")
    env = meta["Environment"]["Variables"]
    ensure(
        meta["Handler"] == "app.aws_entry.migrate"
        and env["DB_HOST"] == database["Endpoint"]
        and env["ADMIN_SECRET_ARN"] == out["AdminSecretArn"]
        and env["DB_SECRET_ARN"] == "iam"
        and meta["LastUpdateStatus"] == "Successful",
        "遷移設定不符",
    )
    http = client.get_function(FunctionName=resources["Http"])
    current = download(http["Code"]["Location"])
    ensure(digest(current) == http["Configuration"]["CodeSha256"], "舊版雜湊不符")
    verify_change(current, candidate)
    backup = site.existing(current)
    for key, (code, _) in backup.items():
        ensure(
            code == current
            and site.state(key)["Environment"]["Variables"]["DB_HOST"]
            == database["Endpoint"],
            "後端版本或資料庫不一致",
        )
    if args.action == "prepare" and meta["CodeSha256"] != digest(candidate):
        ensure(meta["CodeSha256"] == digest(current), "原遷移套件不符")
        folder = local / "release-backups" / datetime.now(UTC).strftime("%Y%m%d-%H%M%S")
        folder.mkdir(parents=True, exist_ok=False)
        (folder / "previous.zip").write_bytes(current)
        for path in ("index.html", "logo.svg"):
            (folder / path).write_bytes(site.read(path)[0])
        print("已備存原版套件與網站入口", folder.name, flush=True)
        site.update("Migrate", candidate, meta["RevisionId"])
    ensure(site.state("Migrate")["CodeSha256"] == digest(candidate), "請先準備遷移套件")
    read = {"action": "inspect-schema"}
    state = invoke(client, migration, read)
    print("目前資料庫", state["revision"], flush=True)
    if args.action == "prepare":
        return
    ensure(state["revision"] in (PREVIOUS, TARGET), "資料庫版本不符")
    ensure(
        (datetime.now(UTC) - database["LatestRestorableTime"]).total_seconds() <= 1800,
        "需等待近期還原點",
    )
    stages = session.client("secretsmanager").describe_secret(
        SecretId=out["AdminSecretArn"]
    )["VersionIdsToStages"]
    ensure(
        any("SPECFLOW_OWNER" in labels for labels in stages.values()),
        "尚未確認登入版本",
    )
    ensure(site.state("Migrate")["CodeSha256"] == digest(candidate), "遷移套件已變動")
    if state["revision"] == PREVIOUS:
        invoke(
            client,
            migration,
            {"action": "upgrade-schema", "from": PREVIOUS, "to": TARGET},
        )
    ensure(
        invoke(client, migration, read) == {"revision": TARGET, "changed": False},
        "無法確認升級",
    )
    print("資料庫已確認", TARGET, flush=True)
    touched = []
    try:
        for key in HANDLERS:
            touched.append(key)
            site.update(key, candidate, backup[key][1])
            print(key, "已核對", flush=True)
    except Exception:
        for key in reversed(touched):
            info = site.state(key)
            if info["CodeSha256"] == digest(candidate):
                site.update(key, current, info["RevisionId"])
        raise
    print("後端已更新，請以相同版本完成正常 CI 及前端發布。")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:  # noqa: BLE001 - 禁止輸出 AWS 識別資訊或預簽網址
        sys.exit(str(exc) if type(exc) is RuntimeError else type(exc).__name__)
