"""以隔離網路、暫存 PostgreSQL 驗證實際 Lambda ZIP，無需 AWS 帳號。"""

import os
import secrets
import subprocess
import time
from pathlib import Path

base = Path(__file__).resolve().parents[1]
bundle = base / ".local/serverless/lambda.zip"
runtime = "public.ecr.aws/lambda/python:3.12"
prefix = "specflow-verify-" + secrets.token_hex(6)


def docker(*args, **kwargs):
    return subprocess.check_output(["docker", *args], **kwargs).decode().strip()


inside = r"""
import os, sys, json, zipfile
os.chdir('/tmp')
with zipfile.ZipFile('/bundle.zip') as z:
    assert not any(n.startswith(('/','../')) or '/.env' in n for n in z.namelist())
    z.extractall('task')
os.chdir('task')
sys.path.insert(0,os.getcwd())
from app import aws_entry as entry
password=os.environ["POSTGRES_PASSWORD"]
admin=os.environ["TEST_ADMIN"]
app_password=os.environ["TEST_APP"]
def secret(key):
    return {"ADMIN_SECRET_ARN":admin, "APP_SECRET_ARN":json.dumps({"password":app_password}),
            "ORIGIN_SECRET_ARN":os.environ["TEST_ORIGIN"]}[key]
entry.secret=secret
entry.configure=lambda:None
os.environ.update(APP_ENV="production",SPECFLOW_LAMBDA="1",SITE_ENABLED="true",JIRA_WORKER_ENABLED="false",
                  ANALYSIS_QUEUE_URL="local",QUEUE_ARN="local-queue",
                  DATABASE_URL="postgresql://postgres:"+password+"@db/specflow")
from app import db, workflow
from alembic import command
from alembic.config import Config
from app.aws_schema import PREVIOUS, TARGET
os.environ.update(DB_SECRET_ARN="iam", ADMIN_SECRET_ARN="test")
def refused(event):
    try:
        entry.migrate(event,None)
    except RuntimeError as e:
        return str(e)=="Existing database requires the reviewed upgrade"
    return False
assert entry.migrate({"action":"migrate"},None)["migrated"]
assert refused({"action":"migrate"})
command.downgrade(Config("alembic.ini"), PREVIOUS)
probe={"action":"inspect-schema"}
upgrade={"action":"upgrade-schema","from":PREVIOUS,"to":TARGET}
assert entry.migrate(probe,None)=={"revision":PREVIOUS,"changed":False}
try:
    entry.migrate(dict(upgrade,to="head"),None)
    raise AssertionError("unreviewed upgrade")
except ValueError:
    pass
check=command.check
def reject(*args):
    raise RuntimeError("simulated drift")
command.check=reject
try:
    entry.migrate(upgrade,None)
    raise AssertionError("missing rollback")
except RuntimeError as e:
    assert str(e)=="simulated drift"
finally:
    command.check=check
assert entry.migrate(probe,None)=={"revision":PREVIOUS,"changed":False}
assert entry.migrate(upgrade,None)=={"revision":TARGET,"changed":True}
with db.engine.connect() as c:
    for perm in ("SELECT", "INSERT", "UPDATE"):
        assert c.exec_driver_sql(f"SELECT has_table_privilege('specflow_runtime','project_decisions','{perm}')").scalar()
    assert not c.exec_driver_sql("SELECT has_table_privilege('specflow_runtime','project_decisions','DELETE')").scalar()
assert entry.migrate(upgrade,None)==entry.migrate(probe,None)=={"revision":TARGET,"changed":False}
assert refused({"action":"migrate"})
db.engine.dispose()
db.engine=db.create_db_engine("postgresql+psycopg://specflow_runtime:"+app_password+"@db/specflow")
db.Session.configure(bind=db.engine)
with db.engine.connect() as c:
    assert not c.exec_driver_sql("SELECT has_schema_privilege('public','CREATE')").scalar()
    assert not c.exec_driver_sql("SELECT has_table_privilege('alembic_version','UPDATE')").scalar()
out=[]
workflow.enqueue=lambda url,job: out.append(job)
session=None
def call(method,path,body=None,token=None,expected=200):
    headers={"content-type":"application/json","x-specflow-origin":os.environ["TEST_ORIGIN"]}
    if token or session:
        headers["authorization"]="Bearer "+(token or session)
    event={"version":"2.0","requestContext":{"http":{"method":method,"path":"/api/"+path,"sourceIp":"127.0.0.1"}},
           "headers":headers,"rawQueryString":"","body":json.dumps(body) if body is not None else ""}
    resp=entry.http(event,None)
    assert resp['statusCode']==expected,(method,path,resp['statusCode'])
    return json.loads(resp['body'])
assert call("GET","access")=={"signup":False,"auto_demo":False}
assert call("GET","accounts")==[]
call("GET","me",token=admin,expected=401)
call("POST","access/token",{"token":"x"*48},expected=401)
session=call("POST","access/token",{"token":admin})["token"]
call("GET","me",token="unknown",expected=401)
assert call("GET","me")["role"]=="Admin"
doc=call("POST","requirements",dict(project="test",title="Launch",source="Email",
    customer="Quality",original="Please add checks for duplicate import records."),expected=201)
path="requirements/"+doc["id"]
assert call("POST",path+"/analyze",{"revision":doc["revision"]},expected=202)["status"]=="Analyzing"
msg={"messageId":"1","eventSourceARN":"local-queue","body":out.pop()}
assert entry.analyze_batch({"Records":[msg,msg]},None)=={"batchItemFailures":[]}
assert call("GET",path)["version"]==2
assert entry.synchronize({"action":"sync"},None)=={"jira":0}
print("PASS: ZIP, fresh bootstrap once, existing database refused, guarded upgrade, drift rollback, restricted runtime, token exchange, HTTP, async job, duplicate, schedule")
"""


def run():
    if not bundle.is_file():
        raise FileNotFoundError("請先執行 infra/package-serverless.ps1")
    for var in ("POSTGRES_PASSWORD", "TEST_ADMIN", "TEST_APP", "TEST_ORIGIN"):
        os.environ[var] = secrets.token_hex(24)
    net = docker("network", "create", "--internal", prefix)
    db = None
    try:
        db = docker(
            "run",
            "-d",
            "--name",
            prefix + "-db",
            "--network",
            net,
            "--network-alias",
            "db",
            "--tmpfs",
            "/var/lib/postgresql/data",
            "-e",
            "POSTGRES_PASSWORD",
            "-e",
            "POSTGRES_DB=specflow",
            "postgres:16-alpine",
        )
        for _ in range(45):
            try:
                docker("exec", db, "pg_isready", "-h", "127.0.0.1", "-U", "postgres")
                break
            except subprocess.CalledProcessError:
                time.sleep(1)
        else:
            raise TimeoutError("PostgreSQL")
        print(
            docker(
                "run",
                "--rm",
                "-i",
                "--network",
                net,
                "--entrypoint",
                "python",
                "--mount",
                f"type=bind,source={bundle},target=/bundle.zip,readonly",
                "-e",
                "POSTGRES_PASSWORD",
                "-e",
                "TEST_ADMIN",
                "-e",
                "TEST_APP",
                "-e",
                "TEST_ORIGIN",
                runtime,
                "-B",
                "-",
                input=inside.encode(),
            )
        )
    finally:
        if db:
            docker("stop", "-t", "3", db)
            docker("rm", db)
        docker("network", "rm", net)


if __name__ == "__main__":
    run()
