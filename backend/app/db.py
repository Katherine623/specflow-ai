import os
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from dotenv import load_dotenv
from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    Uuid,
    create_engine,
    event,
)
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from sqlalchemy.pool import NullPool

load_dotenv(Path(__file__).resolve().parents[2] / ".env")
env = os.getenv
DEMO = (
    env("APP_ENV", "development") in ("development", "private_demo")
    and env("DEMO_LOGIN", "true").lower() == "true"
)


def uuid():
    return str(uuid4())


def now():
    return datetime.now(UTC).replace(tzinfo=None)


def database_url():
    if env("DB_PASSWORD_FILE"):
        from sqlalchemy.engine import URL

        return URL.create(
            "postgresql+psycopg",
            username="specflow",
            password=Path(env("DB_PASSWORD_FILE")).read_text().strip(),
            host="db",
            database="specflow",
        )
    value = env("DATABASE_URL", "sqlite:///./specflow.db")
    if value.startswith(("postgres://", "postgresql://")):
        return "postgresql+psycopg://" + value.split("://", 1)[1]
    return value


def create_db_engine(url):
    # Lambda 在兩次呼叫間會凍結程序。歸還連線時直接斷開，允許 Aurora 休眠。
    options = {"poolclass": NullPool} if env("SPECFLOW_LAMBDA") == "1" else {"pool_pre_ping": True}
    return create_engine(url, hide_parameters=True, **options)


engine = create_db_engine(database_url())
if engine.dialect.name == "sqlite":

    @event.listens_for(engine, "connect")
    def sqlite_fk(dbapi, _):
        dbapi.execute("PRAGMA foreign_keys = ON")
        dbapi.execute("PRAGMA busy_timeout = 10000")


Session = sessionmaker(engine, expire_on_commit=False)


def session():
    with Session() as s:
        yield s


def fk(table, optional=False):
    return Column(Uuid(as_uuid=False), ForeignKey(table + ".id"), index=True, nullable=optional)


def field(default=None):
    return Column(String, nullable=False, default=default)


class Base(DeclarativeBase):
    id = Column(Uuid(as_uuid=False), primary_key=True, default=uuid)
    created_at = Column(DateTime, default=now, nullable=False, index=True)
    updated_at = Column(DateTime, default=now, onupdate=now, nullable=False)


class Tenant(Base):
    __abstract__ = True
    organization_id = fk("organizations")


class Org(Base):
    __tablename__ = "organizations"
    slug = Column(String, unique=True, nullable=False)
    name = field()
    jira_enabled = Column(Boolean, default=True, nullable=False)
    counter = Column(Integer, default=0, nullable=False)


class User(Base):
    __tablename__ = "users"
    name = field()
    email = Column(String, unique=True, nullable=False)


class Member(Tenant):
    __tablename__ = "organization_memberships"
    user_id = fk("users")
    role = field()
    demo = Column(Boolean, default=False, nullable=False)
    token_hash = Column(String, unique=True)
    __table_args__ = (UniqueConstraint("organization_id", "user_id"),)


class Token(Tenant):
    __tablename__ = "sessions"
    member_id = fk("organization_memberships")
    digest = Column(String, unique=True, nullable=False)
    expires = Column(DateTime, nullable=False)


class Project(Tenant):
    __tablename__ = "projects"
    name = field()
    __table_args__ = (UniqueConstraint("organization_id", "name"),)


class Customer(Tenant):
    __tablename__ = "customers"
    name = field()
    __table_args__ = (UniqueConstraint("organization_id", "name"),)


class Requirement(Tenant):
    __tablename__ = "requirements"
    number = Column(Integer, nullable=False)
    customer_id = fk("customers")
    project_id = fk("projects")
    owner_id = fk("users")
    title = field()
    source = field()
    original = field()
    delivery = Column(Date)
    priority = field("Unassigned")
    status = Column(String, default="Draft", nullable=False, index=True)
    version = Column(Integer, nullable=False, default=1)
    revision = Column(Integer, nullable=False, default=1)
    error = Column(String)
    __mapper_args__ = {"version_id_col": revision}  # noqa: RUF012 - SQLAlchemy mapper configuration
    __table_args__ = (UniqueConstraint("organization_id", "number"),)


class Analysis(Tenant):
    __tablename__ = "ai_analyses"
    requirement_id = fk("requirements")
    provider = field()
    model = field()
    prompt_version = field()
    inputs = Column(JSON, nullable=False)
    raw = Column(JSON)
    error = Column(String)


class AnalysisJob(Tenant):
    __tablename__ = "analysis_jobs"
    analysis_id = fk("ai_analyses")
    member_id = fk("organization_memberships")
    revision = Column(Integer, nullable=False)
    previous_status = field()
    state = field("queued")
    __table_args__ = (UniqueConstraint("analysis_id"),)


class Version(Tenant):
    __tablename__ = "requirement_versions"
    requirement_id = fk("requirements")
    analysis_id = fk("ai_analyses", True)
    number = Column(Integer, nullable=False)
    snapshot = Column(JSON, nullable=False)
    result = Column(JSON)
    editor_id = fk("users")
    action = field()
    __table_args__ = (UniqueConstraint("requirement_id", "number"),)


class Question(Tenant):
    __tablename__ = "clarification_questions"
    version_id = fk("requirement_versions")
    code = field()
    content = field()
    priority = field()
    answer = field("")


class Functional(Tenant):
    __tablename__ = "functional_requirements"
    version_id = fk("requirement_versions")
    code = field()
    content = field()
    source_reference = field()
    __table_args__ = (UniqueConstraint("version_id", "code"),)


class Criterion(Tenant):
    __tablename__ = "acceptance_criteria"
    functional_id = fk("functional_requirements")
    content = field()
    category = field()


class Risk(Tenant):
    __tablename__ = "risk_assessments"
    version_id = fk("requirement_versions")
    data = Column(JSON, nullable=False)


class Approval(Tenant):
    __tablename__ = "approval_records"
    version_id = fk("requirement_versions")
    user_id = fk("users")
    decision = field()
    review_seconds = Column(Integer, nullable=False)
    edited = Column(Boolean, nullable=False)


class Issue(Tenant):
    __tablename__ = "jira_issues"
    version_id = fk("requirement_versions")
    mode = field()
    marker = Column(String, unique=True, nullable=False)
    status = field()
    key = Column(String)
    url = Column(String)
    attempts = Column(Integer, default=1, nullable=False)
    remote = field()
    scenario = field()
    __table_args__ = (UniqueConstraint("version_id"),)


class Integration(Tenant):
    __tablename__ = "integration_events"
    requirement_id = fk("requirements")
    event = field()
    details = Column(JSON, nullable=False)


class Audit(Tenant):
    __tablename__ = "audit_logs"
    requirement_id = fk("requirements", True)
    user_id = fk("users")
    action = field()
    details = Column(JSON, nullable=False)


class Usage(Tenant):
    __tablename__ = "ai_usage_logs"
    analysis_id = fk("ai_analyses")
    latency_ms = Column(Integer, nullable=False)
    input_tokens = Column(Integer)
    output_tokens = Column(Integer)


class Feedback(Tenant):
    __tablename__ = "user_feedback"
    requirement_id = fk("requirements")
    user_id = fk("users")
    content = field()


class Delivery(Tenant):
    """每個已建單版本一份最新快照，讀取失敗不覆蓋最後有效值。"""

    __tablename__ = "jira_snapshots"
    issue_id = fk("jira_issues")
    key = Column(String, index=True)
    summary = Column(String)
    status = Column(String)
    category = Column(String)
    category_key = Column(String)
    stage = Column(String, index=True)
    assignee = Column(String)
    priority = Column(String)
    due_date = Column(Date, index=True)
    remote_updated_at = Column(DateTime)
    resolution = Column(String)
    url = Column(String)
    run_number = Column(Integer, nullable=False, server_default="0")
    sync_state = field("pending")
    last_synced_at = Column(DateTime)
    next_sync_at = Column(DateTime, index=True)
    retry_after = Column(DateTime)
    failures = Column(Integer, default=0, nullable=False)
    error_code = Column(String)
    __table_args__ = (UniqueConstraint("issue_id"),)


class SyncRun(Tenant):
    __tablename__ = "jira_sync_runs"
    issue_id = fk("jira_issues")
    ordinal = Column(Integer, nullable=False, server_default="0")
    __table_args__ = (Index("uq_sync_run_ordinal", "issue_id", "ordinal", unique=True),)
    actor_id = fk("users", True)
    trigger = field()
    outcome = field()
    code = Column(String)
    retry_at = Column(DateTime)
    remote_updated_at = Column(DateTime)
    changes = Column(JSON, nullable=False)


class WebhookReceipt(Tenant):
    __tablename__ = "jira_webhook_events"
    issue_id = fk("jira_issues")
    event_id = field()
    body_digest = field()
    event_at = Column(DateTime)
    state = Column(String, nullable=False, index=True)
    duplicates = Column(Integer, nullable=False, default=0)
    __table_args__ = (
        UniqueConstraint("organization_id", "event_id"),
        UniqueConstraint("organization_id", "body_digest"),
    )


class StatusHistory(Tenant):
    __tablename__ = "jira_status_history"
    issue_id = fk("jira_issues")
    run_id = fk("jira_sync_runs")
    previous = Column(String)
    status = field()
    category = field()
    remote_updated_at = Column(DateTime, nullable=False)
