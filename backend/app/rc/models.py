"""所有跨系統資料皆以會員組織為範圍，不保存外部憑證。"""

from sqlalchemy import JSON, Boolean, Column, Date, DateTime, Integer, String, UniqueConstraint

from ..db import Tenant, field, fk, now


def payload():
    return Column(JSON, nullable=False, default=dict)


def unique(*cols):
    return (UniqueConstraint("organization_id", *cols),)


class Repo(Tenant):
    __tablename__ = "repositories"
    name = field()
    mode = field()
    scope = field("managed")
    data = payload()
    enabled = Column(Boolean, nullable=False, default=True)
    due = Column(DateTime, index=True, nullable=False, default=now)
    synced = Column(DateTime)
    retry = Column(DateTime)
    failures = Column(Integer, nullable=False, default=0)
    __table_args__ = unique("name", "mode")


class RepoSync(Tenant):
    __tablename__ = "repository_syncs"
    repo_id = fk("repositories")
    trigger = field()
    outcome = field()
    code = Column(String)
    retry = Column(DateTime)
    event_id = Column(String)
    __table_args__ = unique("event_id")


class Link(Tenant):
    __tablename__ = "development_links"
    version_id = fk("requirement_versions")
    repo_id = fk("repositories")
    pr = Column(Integer, nullable=False, default=0)
    sha = field()
    files = Column(JSON, nullable=False, default=list)
    state = field()
    reason = field()
    actor_id = fk("users", True)
    __table_args__ = unique("version_id", "repo_id", "pr", "sha")


class Report(Tenant):
    __tablename__ = "test_reports"
    repo_id = fk("repositories")
    version_id = fk("requirement_versions")
    sha = field()
    source = field()
    environment = field()
    executed = Column(DateTime, nullable=False)
    digest = field()
    data = payload()
    __table_args__ = unique("digest")


class Plan(Tenant):
    __tablename__ = "test_plans"
    version_id = fk("requirement_versions")
    name = field()
    suite = field()
    environment = field()
    __table_args__ = unique("version_id", "name", "suite")


class Case(Tenant):
    __tablename__ = "test_cases"
    plan_id = fk("test_plans")
    title = field()
    category = field()
    preconditions = field()
    steps = field()
    expected = field()
    confirmed_by = fk("users", True)
    __table_args__ = unique("plan_id", "title")


class Mapping(Tenant):
    __tablename__ = "criterion_cases"
    case_id = fk("test_cases")
    criterion_id = fk("acceptance_criteria")
    __table_args__ = unique("case_id", "criterion_id")


class Execution(Tenant):
    __tablename__ = "test_executions"
    case_id = fk("test_cases")
    tester_id = fk("users")
    status = field()
    actual = field()
    evidence = field()
    environment = field()
    sha = Column(String)
    report_id = fk("test_reports", True)
    sequence = Column(Integer, nullable=False)
    __table_args__ = unique("case_id", "sequence")


class Defect(Tenant):
    __tablename__ = "defects"
    case_id = fk("test_cases")
    execution_id = fk("test_executions")
    owner = field()
    title = field()
    state = field()
    retest_id = fk("test_executions", True)


class Decision(Tenant):
    __tablename__ = "acceptance_decisions"
    version_id = fk("requirement_versions")
    signer_id = fk("users")
    phase = field()
    status = field()
    comment = field()
    reason = field("")
    evidence = field()
    baseline = field()
    ordinal = Column(Integer, nullable=False)
    __table_args__ = unique("version_id", "ordinal")


class Release(Tenant):
    __tablename__ = "project_releases"
    name = field()
    version_id = fk("requirement_versions")
    actor_id = fk("users")
    decision_id = fk("acceptance_decisions")
    __table_args__ = unique("version_id", "name")


class Source(Tenant):
    __tablename__ = "source_records"
    provider = field()
    external = field()
    mode = field()
    data = payload()
    requirement_id = fk("requirements", True)
    history = Column(JSON, nullable=False, default=list)
    __table_args__ = unique("provider", "external", "mode")


class Document(Tenant):
    __tablename__ = "knowledge_documents"
    kind = field()
    title = field()
    body = field()
    source = field()
    revision = Column(Integer, nullable=False)
    owner_id = fk("users")
    access = field()
    active = Column(Boolean, nullable=False, default=True)
    mode = field()
    metadata_json = payload()
    __table_args__ = unique("source", "revision", "owner_id")


class Chunk(Tenant):
    __tablename__ = "knowledge_chunks"
    document_id = fk("knowledge_documents")
    position = Column(Integer, nullable=False)
    content = field()
    vector = Column(JSON, nullable=False)
    __table_args__ = unique("document_id", "position")


class Assessment(Tenant):
    __tablename__ = "impact_assessments"
    version_id = fk("requirement_versions")
    previous_id = fk("requirement_versions", True)
    analyst_id = fk("users")
    data = payload()


class Raid(Tenant):
    __tablename__ = "raid_items"
    requirement_id = fk("requirements")
    dependency_id = fk("requirements", True)
    category = field()
    title = field()
    owner = field()
    mitigation = field()
    evidence = field()
    status = field()
    due = Column(Date)
    probability = Column(Integer, nullable=False)
    impact = Column(Integer, nullable=False)


class Policy(Tenant):
    __tablename__ = "project_policies"
    high = Column(Integer, nullable=False, default=15)
    medium = Column(Integer, nullable=False, default=6)
    __table_args__ = unique()


class Scenario(Tenant):
    __tablename__ = "demo_scenarios"
    code = field()
    requirement_id = fk("requirements")
    __table_args__ = unique("code")


class LocalAccount(Tenant):
    __tablename__ = "local_accounts"
    member_id = fk("organization_memberships")
    password_hash = field()
    __table_args__ = (UniqueConstraint("member_id"),)


class Task(Tenant):
    __tablename__ = "work_tasks"
    project_id = fk("projects", True)
    assignee_id = fk("organization_memberships")
    creator_id = fk("organization_memberships")
    requirement_id = fk("requirements", True)
    title = field()
    detail = field("")
    status = field("todo")
    priority = field("normal")
    due = Column(Date, index=True)
    forecast_due = Column(Date)
    remaining_days = Column(Integer)
    revision = Column(Integer, nullable=False, default=1)
    __mapper_args__ = {"version_id_col": revision}  # noqa: RUF012


class TaskEvent(Tenant):
    __tablename__ = "work_task_events"
    task_id = fk("work_tasks")
    author_id = fk("organization_memberships")
    comment = field("")
    changes = payload()
    revision = Column(Integer, nullable=False)
    __table_args__ = unique("task_id", "revision")


class ProjectPlan(Tenant):
    __tablename__ = "project_plans"
    project_id = fk("projects")
    owner_id = fk("organization_memberships", True)
    start = Column(Date)
    due = Column(Date)
    status = field("planned")
    milestones = Column(JSON, nullable=False, default=list)
    rollback_confirmed = Column(Boolean, nullable=False, default=False)
    revision = Column(Integer, nullable=False, default=1)
    __table_args__ = unique("project_id")
    __mapper_args__ = {"version_id_col": revision}  # noqa: RUF012


class ProjectDecision(Tenant):
    __tablename__ = "project_decisions"
    project_id = fk("projects")
    requester_id = fk("organization_memberships")
    owner_id = fk("organization_memberships")
    question = field()
    impact = field()
    options = Column(JSON, nullable=False)
    due = Column(Date, nullable=False)
    closed_by = fk("organization_memberships", True)
    closed_at = Column(DateTime)
    choice = Column(Integer)
    reason = Column(String)
    revision = Column(Integer, nullable=False, default=1)
    __mapper_args__ = {"version_id_col": revision}  # noqa: RUF012


class Dependency(Tenant):
    __tablename__ = "work_dependencies"
    task_id = fk("work_tasks")
    required_id = fk("work_tasks")
    __table_args__ = unique("task_id", "required_id")


class ChangeChoice(Tenant):
    __tablename__ = "change_choices"
    version_id = fk("requirement_versions")
    baseline_id = fk("requirement_versions")
    actor_id = fk("users")
    option = field()
    reason = field()
    proposal = field()
    evidence = payload()


class AcceptanceMark(Tenant):
    __tablename__ = "acceptance_marks"
    version_id = fk("requirement_versions")
    actor_id = fk("users")
    code = field()
    state = field()
    comment = field()
    evidence = field()
    reason = field()
    ordinal = Column(Integer, nullable=False)
    __table_args__ = unique("version_id", "code", "ordinal")


class AdviceJob(Tenant):
    __tablename__ = "advice_jobs"
    member_id = fk("organization_memberships")
    kind = field()
    state = field("queued")
    data = payload()
