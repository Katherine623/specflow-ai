# SpecFlow AI

**English** · [繁體中文](README.zh-TW.md)

## Project Overview

SpecFlow AI helps technical project managers decide whether a change is ready to ship. It connects a customer's original request to the approved scope, engineering work, test results and acceptance decisions. The interface supports Traditional Chinese and English.

![Work overview with priorities, project risks and integration activity](docs/screenshots/overview-1440.png)

## Business Problem

A Jira ticket can be closed while a customer is still waiting for a fix. A passing build may cover an earlier commit. When the scope changes, a TPM needs to know which evidence still applies and who should act next.

## Solution

Start with overdue work and blockers. Open a requirement to compare revisions, review the linked issue and check the commit behind the build. Follow each acceptance criterion to its test record before making a release decision.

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
| Salesforce | Implemented. Cases and accounts tested with simulated responses only. |
| Confluence | Implemented. Page import tested with simulated responses only. |
| Amazon Bedrock | Live Nova Lite inference on AWS with synthetic requests. |
| Ollama | Local Llama 3.2 inference verified in an isolated development workspace. |
| OpenAI | Adapter implemented. Live inference unverified. |

## Testing & Validation

[CI run on 2026-12-23](https://github.com/Katherine623/specflow-ai/actions/runs/51292049166) · `480b5ae` · [Evidence and earlier results](docs/Portfolio_Evidence.md)

| Check | Verified result |
|---|---|
| pytest | 270 passed on SQLite. PostgreSQL 16 reran the same suite with 269 passed and 1 skipped. The 19 pgvector checks are a subset. |
| Vitest | 17 files, 48 tests passed. |
| Playwright | 33 Chromium scenarios passed. |
| Infrastructure | On 2026-12-26, 12 tests passed locally. CI runs 10 deployment tests. The other 2 cover the Bedrock bridge. |

Automated tests cover release blocking and sign-off rules. Sandbox integration checks and UAT rehearsals used fictional data. Formal enterprise acceptance remains open.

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

- [Three-minute walkthrough](docs/Three_Minute_Demo.md) · [User guide](docs/17_User_Manual.md) · [Local tests](docs/V1_TEST_REPORT.md)
- [Architecture](docs/05_System_Architecture.md) · [API](docs/07_API_Specification.md) · [Data model](docs/06_Database_ERD.md) · [AWS deployment](docs/27_AWS_Serverless.md)
- [Evaluation method](docs/10_AI_Evaluation_Plan.md) · [Development history](DEVELOPMENT_STATUS.md)

## Known Limitations

The checks above do not demonstrate a complete enterprise rollout. Model calls verify execution and output structure. Accuracy, time savings and business impact require independent evaluation.
