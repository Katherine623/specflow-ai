# SpecFlow AI

**English** · [繁體中文](README.zh-TW.md)

## Project Overview

SpecFlow AI helps technical project managers decide whether a change is ready to ship. It connects a customer's original request to the approved scope, engineering work, test results and acceptance decisions. The interface supports Traditional Chinese and English.

![Work overview with priorities, project risks and integration activity](docs/screenshots/overview-1440.png)

## Business Problem

A customer reports that a manager can export another department’s data. Support captures the case, the specification changes, and engineering closes the ticket. Before promising a release, the TPM still needs to know which rule was approved, which build was tested and who accepted the result.

In a [review of 40 job descriptions](docs/29_TPM_Field_Review.md), 37 mentioned risk and 29 mentioned dependencies. The questions below translate those responsibilities into daily decisions. The example is fictional.

## Solution

| What the TPM needs to know | What to check in SpecFlow AI |
|---|---|
| Has someone already logged this request? | Convert a Salesforce case once. Reopening the same case link returns the linked requirement. |
| Did the scope change after approval? | Check the Confluence page revision against the approved requirement and compare edited versions. |
| Who needs to act before the deadline? | Identify the owner of a blocking task and the work that depends on it. |
| Does the passing build cover this fix? | Match the Jira issue and GitHub pull request to the commit tested by CI. |
| Can we release? | Review failed checks, open defects and missing SIT or UAT decisions before recording the outcome. |

The integration hub illustrates the workflow with built-in records. Live case sync and restricted page imports use separate, authorized connections. See [verification scope](docs/Portfolio_Evidence.md).

## Key Features

- **Scope.** Review a draft against source excerpts, resolve open questions and approve a specific version.
- **Risk.** Track deadlines, dependencies, owners and next actions across projects.
- **Delivery.** Inspect customer cases, specifications, Jira issues and GitHub checks in the integration hub.
- **Release readiness.** Identify missing tests, unresolved defects and outstanding approvals.
- **Reporting.** Prepare bilingual weekly updates. On the private AWS site, users confirm each paid model request.

## End-to-End Workflow

```mermaid
flowchart TD
    A["Customer request"] --> B["AI analysis"] --> C{"Human approval?"}
    C -->|Revise| B
    C -->|Approved| D["Confirm Jira creation"] --> E["GitHub PR and CI"]
    E --> F["System integration testing (SIT)"] --> G["User acceptance testing (UAT)"]
    G --> H{"Release criteria met?"}
    H -->|No| I["Hold and review gaps"]
    H -->|Yes| J["Record release decision"]
```

The diagram shows the intended review path. Jira completion cannot grant UAT approval. Recording a decision does not deploy the customer's software.

## System Architecture

The Vue client calls FastAPI through a same-origin API. The backend checks tenant membership and role permissions, stores revisions and audit events, and synchronizes external records. On AWS, CloudFront serves the web application from S3 and routes API requests through API Gateway to Lambda. SQS queues analysis jobs.

## Technology Stack

| Layer | Technologies |
|---|---|
| Web | Vue 3, TypeScript, Vite, Pinia, ECharts |
| API | Python 3.12, FastAPI, Pydantic, SQLAlchemy, Alembic |
| Data | PostgreSQL, Aurora PostgreSQL, SQLite (local) |
| Delivery | Docker Compose, GitHub Actions, AWS SAM |

## Integrations

These checks used fictional data. Current connections depend on workspace settings. Built-in connectors sync once when a PM or admin first opens the integration hub.

| Service | Verification scope |
|---|---|
| Jira Cloud | Live sandbox. OAuth, issue creation and status reads. |
| GitHub App | Live private repository. Read-only access and CI sync verified. |
| Salesforce | Live Developer Edition. An isolated SDK connection imported one test case. A second sync created no duplicate. Two conversions returned the same draft. Account and opportunity data remain unverified. |
| Confluence | Live Confluence Cloud. A scoped, read-only connection imported the matching specification. Reimporting the same revision returned the same document. |
| Amazon Bedrock | Live Nova Lite inference on AWS with synthetic requests. |
| Ollama | Local Llama 3.2 inference verified in an isolated development workspace. |
| OpenAI | Adapter implemented. Live inference unverified. |

The Tokyo private workspace read one Salesforce Developer Edition case and its Confluence specification. After human approval, the application created one Jira issue for the approved revision. The GitHub App synced the private test pull request and its successful CI run. Business acceptance remains pending.

## Testing & Validation

[CI run #36](https://github.com/Katherine623/specflow-ai/actions/runs/51979200699) · `main` at `37058b8` · 2026-12-27 (Taipei) · [Local results and earlier runs](docs/Portfolio_Evidence.md)

| Check | Verified CI result |
|---|---|
| pytest | SQLite passed all 283 tests. PostgreSQL 16 ran the same suite with 282 passed and 1 skipped. |
| pgvector | All 19 tests passed. These are a subset of the 283 backend tests. |
| Vitest | 50 tests passed across 17 files. |
| Playwright | 33 Chromium scenarios passed. |
| Infrastructure | 10 deployment tests passed. The local suite also covers 2 Bedrock bridge tests. |

Automation checks release blocking and sign-off rules. The separate sandbox exercise used fictional data. Of the 6 SIT cases, 3 passed and 3 remained blocked. UAT rehearsals do not establish formal enterprise acceptance.

## Getting Started

With Docker Compose installed, run from the repository root.

```bash
docker compose up --build
```

Open [localhost:5173](http://localhost:5173). The interface starts in Traditional Chinese. Use the globe button to switch to English. Select **Sign in**, expand **Sign in with an account**, then choose **Meridian Works · Alex Chen (PM)**. Run `docker compose down` to stop services and keep the data volumes.

The default workspace uses fictional records, rules and built-in connectors. No external accounts are required. For optional connections, copy `.env.example` to `.env`, disable demo login, restrict `LIVE_ORG` and supply credentials privately. See [connection settings](docs/V1_INTEGRATION_STATUS.md) and [Windows Jira OAuth](docs/35_Jira_OAuth.md).

<details>
<summary>Backend settings for optional services</summary>

For a production workspace, set `APP_ENV=production`, `DEMO_LOGIN=false` and a random `ADMIN_TOKEN` of at least 32 characters. Set only the variables for services you use. Keep secrets out of Git.

| Service | Backend variables |
|---|---|
| Jira Cloud | `JIRA_MODE=live`, `JIRA_BASE_URL`, `JIRA_PROJECT_KEY`, `JIRA_EMAIL`, `JIRA_API_TOKEN` |
| GitHub | `GITHUB_READ_ENABLED`, `GITHUB_INSTALLATION_TOKEN`, `GITHUB_REPOSITORIES` |
| Salesforce | `SALESFORCE_READ_ENABLED`, `SALESFORCE_URL`, `SALESFORCE_ACCESS_TOKEN` |
| Confluence | `CONFLUENCE_READ_ENABLED`, `CONFLUENCE_CLOUD_ID`, `CONFLUENCE_TOKEN`, `CONFLUENCE_MEMBER_ID` |
| OpenAI | `AI_MODE=openai`, `OPENAI_API_KEY`, `OPENAI_MODEL` |

Windows Jira OAuth is an alternative to email and API token authentication. For local Ollama, use `APP_ENV=development`, `DEMO_LOGIN=false` and `AI_MODE=ollama` with `llama3.2:latest` installed.

</details>

With development dependencies installed, run the suites in an isolated test environment.

```bash
cd backend && python -m pytest -q
cd ../frontend && npm test && npm run e2e
```

## Documentation

- [Three-minute walkthrough](docs/Three_Minute_Demo.md) · [User guide](docs/17_User_Manual.md) · [Test report](docs/V1_TEST_REPORT.md)
- [Architecture](docs/05_System_Architecture.md) · [API](docs/07_API_Specification.md) · [Data model](docs/06_Database_ERD.md) · [AWS deployment](docs/27_AWS_Serverless.md)
- [Evaluation method](docs/10_AI_Evaluation_Plan.md) · [Development history](DEVELOPMENT_STATUS.md)

## Known Limitations

The checks above do not demonstrate a complete enterprise rollout. Model calls verify execution and output structure. Accuracy, time savings and business impact require independent evaluation.
