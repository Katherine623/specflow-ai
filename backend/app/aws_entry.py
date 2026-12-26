"""SAM 使用不同 IAM 角色呼叫四個入口。只在正式 Lambda 讀取 Secrets Manager。"""

import hmac
import json
import os
import time
from functools import lru_cache
from pathlib import Path
from uuid import UUID


@lru_cache
def secrets_client():
    import boto3
    from botocore.config import Config

    return boto3.client(
        "secretsmanager",
        config=Config(connect_timeout=2, read_timeout=3, retries={"total_max_attempts": 2}),
    )


def secret(key, **options):
    return secrets_client().get_secret_value(SecretId=os.environ[key], **options)["SecretString"]


@lru_cache
def configure():
    if os.getenv("SPECFLOW_LAMBDA") != "1" or os.getenv("APP_ENV") not in {"production", "private_demo"}:
        raise RuntimeError("Missing production settings")
    from sqlalchemy import URL

    if os.getenv("DB_SECRET_ARN") == "iam":
        import boto3

        token = boto3.client("rds").generate_db_auth_token(
            DBHostname=os.environ["DB_HOST"], Port=5432, DBUsername="postgres"
        )
        db = {"username": "postgres", "password": token}
    else:
        db = json.loads(secret("DB_SECRET_ARN"))
    url = URL.create(
        "postgresql+psycopg",
        username=db["username"],
        password=db["password"],
        host=os.environ["DB_HOST"],
        port=5432,
        database=os.getenv("DB_NAME", "specflow"),
        query={
            "sslmode": "verify-full",
            "sslrootcert": str(Path(__file__).parent.parent / "rds.pem"),
            "connect_timeout": "23",
        },
    )
    os.environ.update(
        DATABASE_URL=url.render_as_string(hide_password=False),
        DEMO_LOGIN="true" if os.getenv("APP_ENV") == "private_demo" else "false",
        DEMO_AUTO_LOGIN="true" if os.getenv("APP_ENV") == "private_demo" else "false",
        LOCAL_SIGNUP="false",
        JIRA_WORKER_ENABLED="false",
        GITHUB_WORKER_ENABLED="false",
        HIDE_API_DOCS="true",
    )


@lru_cache
def origin_key():
    return secret("ORIGIN_SECRET_ARN")


OWNER_CACHE_SECONDS = 60
owner_cache = {}


def owner_key():
    from .owner_password import STAGE

    # 每個容器最多沿用 60 秒，減少 Secrets Manager 呼叫。更換密碼後最慢 60 秒在所有容器生效。
    stamp = time.monotonic()
    cached = owner_cache.get("record")
    if cached and stamp - cached[0] < OWNER_CACHE_SECONDS:
        return cached[1]
    value = secret("OWNER_SECRET_ARN", VersionStage=STAGE)
    owner_cache["record"] = (stamp, value)
    return value


def viewer(event):
    """CloudFront 將連線位址附加在 X-Forwarded-For 最後，API Gateway 再附加 CloudFront 節點位址。

    用戶端自帶的前段位址不可信，只取 CloudFront 附加的位址作為後續計數的來源。
    """
    headers = event["headers"]
    http = event.setdefault("requestContext", {}).setdefault("http", {})
    source = http.get("sourceIp") or ""
    hops = [hop.strip() for hop in (headers.get("x-forwarded-for") or "").split(",")]
    hops = [hop for hop in hops if hop]
    if len(hops) > 1 and hops[-1] == source:
        hops.pop()
    client = (hops[-1] if hops else source)[:64] or "unknown"
    http["sourceIp"] = headers["x-forwarded-for"] = client
    return client


@lru_cache
def adapter():
    from mangum import Mangum

    from .main import app

    return Mangum(app, lifespan="off")


def http(event, context):
    headers = event["headers"] = event.get("headers") or {}
    key = headers.pop("x-specflow-origin", "")
    if (
        os.getenv("SITE_ENABLED") != "true"
        or len(key) != 48
        or not key.isascii()
        or not hmac.compare_digest(key, origin_key())
    ):
        return {"statusCode": 403, "body": "Forbidden"}
    viewer(event)
    if os.getenv("APP_ENV") == "private_demo":
        from .owner_gate import authorize, needs_record, response

        # 未帶擁有者 Cookie 的請求直接拒絕，不呼叫 Secrets Manager，避免匿名流量產生費用。
        if not needs_record(event):
            return response(401, "Owner login required")
        failure = authorize(event, owner_key())
        if failure:
            return failure
        event["verifiedOwner"] = True
    configure()
    return adapter()(event, context)


def analyze_batch(event, context):
    configure()
    from .workflow import process_job

    failures = []
    for record in event["Records"]:
        try:
            if record.get("eventSourceARN") != os.environ["QUEUE_ARN"]:
                raise ValueError("Wrong source")
            body = record["body"]
            if body.startswith("advice:"):
                from .rc.advice import process_advice

                process_advice(str(UUID(body.removeprefix("advice:"))))
            else:
                process_job(str(UUID(body)))
        except Exception:  # noqa: BLE001 - 交由 SQS 個別重試
            # 只回覆 SQS 識別碼，避免工作內容和憑證進入日誌。
            failures.append({"itemIdentifier": record["messageId"]})
    return {"batchItemFailures": failures}


def synchronize(event, context):
    if event == {"action": "verify-delivery"}:
        configure()
        from .db import Session
        from .delivery_bridge import verify_sources

        with Session() as s:
            return verify_sources(s)
    if event == {"action": "workday-activities"}:
        configure()
        from .db import Session
        from .rc.workday import activities

        with Session() as s:
            return activities(s)
    if event == {"action": "provision-workday"}:
        configure()
        from .db import Session
        from .rc.workday import create_samples

        with Session() as s:
            return {"workspace": create_samples(s, private_site=True).slug}
    if event == {"action": "provision-delivery"}:
        configure()
        from .db import Session
        from .delivery_bridge import provision

        with Session() as s:
            provision(s)
        return {"provisioned": True}
    if event != {"action": "sync"}:
        raise ValueError("Unsupported event")
    configure()
    from .rc.connectors import due
    from .sync import run_due

    count = run_due(limit=10)
    due()
    return {"jira": count}


def grant_runtime(engine, password):
    from psycopg import sql

    with engine.begin() as connection:
        raw = connection.connection.driver_connection
        if not raw.execute("SELECT 1 FROM pg_roles WHERE rolname='specflow_runtime'").fetchone():
            raw.execute("CREATE ROLE specflow_runtime LOGIN")
        hashed = raw.pgconn.encrypt_password(password.encode(), b"specflow_runtime", b"scram-sha-256")
        raw.execute(
            sql.SQL("ALTER ROLE specflow_runtime PASSWORD {}").format(sql.Literal(hashed.decode()))
        )
        raw.execute("REVOKE CREATE ON SCHEMA public FROM PUBLIC")
        raw.execute("GRANT USAGE ON SCHEMA public TO specflow_runtime")
        raw.execute(
            "GRANT SELECT,INSERT,UPDATE,DELETE ON ALL TABLES IN SCHEMA public TO specflow_runtime"
        )
        raw.execute("REVOKE ALL ON alembic_version FROM specflow_runtime")
        raw.execute("REVOKE DELETE ON project_decisions, advice_jobs FROM specflow_runtime")
        raw.execute("GRANT USAGE,SELECT ON ALL SEQUENCES IN SCHEMA public TO specflow_runtime")


def migrate(event, context):
    if isinstance(event, dict) and event.get("action") in ("inspect-schema", "upgrade-schema"):
        if os.getenv("DB_SECRET_ARN") != "iam" or not os.getenv("ADMIN_SECRET_ARN"):
            raise RuntimeError("Migration function required")
        configure()
        from .aws_schema import review
        from .db import engine

        return review(engine, event)
    if event != {"action": "migrate"}:
        raise ValueError("Explicit migration required")
    configure()
    from alembic import command
    from alembic.config import Config

    from .auth import bootstrap
    from .db import Session, engine
    from .sync import backfill

    config = Config("alembic.ini")
    command.upgrade(config, "head")
    command.check(config)
    grant_runtime(engine, json.loads(secret("APP_SECRET_ARN"))["password"])
    os.environ["ADMIN_TOKEN"] = secret("ADMIN_SECRET_ARN")
    try:
        with Session() as s:
            bootstrap(s)
            backfill(s)
    finally:
        os.environ.pop("ADMIN_TOKEN", None)
    return {"migrated": True}
