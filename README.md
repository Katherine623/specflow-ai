# SpecFlow AI

AI 智慧需求分析與專案交付管理平台。把客戶原文整理成可核准、可追蹤的需求，並集中呈現 Jira、GitHub、Salesforce 與 Confluence 的交付動態。介面預設繁體中文，可切換英文。

![工作總覽](docs/screenshots/overview-1440.png)

## 主要功能

- **需求分析**：從客戶原文產生摘要、待確認問題、驗收條件與風險，每一項都附原文引用；人工核准後才建立 Jira 工單。
- **交付追蹤**：工作總覽、專案追蹤與風險中心使用同一套判斷，逾期、受阻與待驗收的數字在每個畫面一致。
- **整合中心**：集中顯示 Salesforce 客訴、Confluence 規格、Jira 工單與 GitHub CI 的最新動態；使用內建連線的工作區第一次開啟時會自動同步一次。
- **發布準備**：Jira 完成不等於可以發布，CI、測試與驗收都通過才放行。
- **AI 助手與週報**：查詢工作區、產生中英文週報；AWS 私人站可在逐次確認後使用 Amazon Bedrock。

## 快速開始

安裝 Docker 後，在專案根目錄執行：

```bash
docker compose up --build
```

開啟 http://localhost:5173 ，按右上角「登入工作區」，展開「選擇帳號登入」，選 **Meridian Works · Alex Chen（PM）**。停止時執行 `docker compose down`，資料會保留。

預設不需要任何外部帳號：AI 分析使用內建規則引擎，外部系統使用內建連線。畫面中的企業、人員與案件都是預先建立的資料，不代表真實客戶。

## 連接外部服務

複製 `.env.example` 為 `.env`，設定 `APP_ENV=production`、`DEMO_LOGIN=false` 與 `ADMIN_TOKEN`（至少 32 字元的隨機值），再依需要開啟：

| 服務 | 用途 | 主要設定 |
|---|---|---|
| OpenAI | 需求分析 | `AI_MODE=openai`、`OPENAI_API_KEY`、`OPENAI_MODEL` |
| Jira Cloud | 建立與追蹤工單 | `JIRA_MODE=live`、`JIRA_BASE_URL`、`JIRA_EMAIL`、`JIRA_API_TOKEN`、`JIRA_PROJECT_KEY`，或使用 [OAuth](docs/35_Jira_OAuth.md) |
| GitHub | PR 與 CI 結果（唯讀） | `GITHUB_READ_ENABLED`、`GITHUB_INSTALLATION_TOKEN`、`GITHUB_REPOSITORIES` |
| Salesforce | 客訴案件與客戶（唯讀） | `SALESFORCE_READ_ENABLED`、`SALESFORCE_URL`、`SALESFORCE_ACCESS_TOKEN` |
| Confluence | 規格頁（唯讀） | `CONFLUENCE_READ_ENABLED`、`CONFLUENCE_CLOUD_ID`、`CONFLUENCE_TOKEN`、`CONFLUENCE_MEMBER_ID`（可匯入的管理員） |

外部服務只在正式模式的主要工作區使用。缺少憑證時，Jira 改用內建工單追蹤，其他服務維持未連線。請勿將金鑰寫入程式碼或 Git。

## 技術架構

| 層 | 技術 |
|---|---|
| 前端 | Vue 3、TypeScript、Vite、Pinia、ECharts |
| 後端 | Python 3.12、FastAPI、Pydantic、SQLAlchemy、Alembic |
| 資料庫 | PostgreSQL（本機開發可用 SQLite） |
| 部署 | Docker Compose；AWS Lambda、API Gateway、SQS、Aurora PostgreSQL、S3、CloudFront（AWS SAM） |

## 測試與部署

```bash
cd backend && python -m pytest -q
cd ../frontend && npm test && npm run e2e
```

推送或建立 PR 時，GitHub Actions 會執行 lint、單元、整合、PostgreSQL 與 Chromium 端對端測試；推送到 main 且全部通過後，自動部署到 AWS 私人站。詳見 [AWS 部署](docs/27_AWS_Serverless.md) 與 [本機測試](docs/V1_TEST_REPORT.md)。

## 文件

[三分鐘展示](docs/Three_Minute_Demo.md) · [操作手冊](docs/17_User_Manual.md) · [API](docs/07_API_Specification.md) · [系統架構](docs/05_System_Architecture.md) · [資料庫 ERD](docs/06_Database_ERD.md) · [評估方法](docs/10_AI_Evaluation_Plan.md) · [實測證據](docs/Portfolio_Evidence.md) · [開發紀錄](DEVELOPMENT_STATUS.md)

## 已知限制

AI 評估以內建案例做回歸檢查，尚未以真實使用者或外部模型驗證品質。Salesforce 與 Confluence 連線尚未以真實帳號實測。正式企業驗收與商業成效仍待驗證。
