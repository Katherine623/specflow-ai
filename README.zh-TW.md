# SpecFlow AI

[English](README.md) · **繁體中文**

## 專案概覽

SpecFlow AI 協助技術專案經理判斷一項變更能否發布。從客戶原文出發，逐版追蹤核准範圍、工程進度、測試結果與驗收決定。介面支援繁體中文與英文。

![工作總覽，顯示優先事項、專案風險與外部動態](docs/screenshots/overview-1440.png)

## 業務問題

客戶反映主管可以匯出其他部門的資料。客服建立案件、規格修改、工程師關閉工單後，TPM 在承諾上線前仍得核對三件事。當初核准哪一條權限規則？測的是哪個版本？誰驗收了結果？

[40 份職缺樣本](docs/29_TPM_Field_Review.md)中，37 份提及風險、29 份提及相依關係。下表把這些職責轉成日常交付問題，情境為虛構案例。

## 解決方式

| TPM 要回答的問題 | 在 SpecFlow AI 如何核對 |
|---|---|
| 這筆客訴有人建過需求嗎？ | 將 Salesforce 案件轉成需求，再從同一案件進入時取回已關聯的需求。 |
| 核准後規格改了嗎？ | 對照 Confluence 頁面版次與已核准需求，逐版比較修訂內容。 |
| 交期前該先找誰？ | 查出阻擋進度的前置任務、負責人及受到影響的後續工作。 |
| 通過測試的程式包含這次修正嗎？ | 將 Jira 工單與 GitHub PR 對應到 CI 實際測試的提交。 |
| 現在能發布嗎？ | 檢查失敗的測試、未結缺陷與缺少的 SIT 或 UAT 決定，再記錄結果。 |

整合中心用內建資料呈現流程。真實案件同步與受限頁面匯入各自需要授權，詳見[驗證範圍](docs/Portfolio_Evidence.md)。

## 核心功能

- **需求管理**　對照原文審閱草稿，釐清問題，核准指定版本。
- **風險管理**　跨專案追蹤期限、相依性、負責人與下一步行動。
- **交付追蹤**　在整合中心檢視客戶案件、規格、Jira 工單和 GitHub 檢查結果。
- **發布判斷**　找出缺漏的測試、未解決的缺陷與待簽核項目。
- **進度溝通**　整理中英文週報。AWS 私人站每次呼叫付費模型都需使用者確認。

## 端到端流程

```mermaid
flowchart TD
    A["客戶提出需求"] --> B["AI 分析"] --> C{"人工核准？"}
    C -->|修訂| B
    C -->|核准| D["另行確認 Jira 建單"] --> E["GitHub PR 與 CI"]
    E --> F["系統整合測試 SIT"] --> G["使用者驗收測試 UAT"]
    G --> H{"符合發布條件？"}
    H -->|否| I["暫緩並檢查缺口"]
    H -->|是| J["記錄發布決定"]
```

圖中呈現預期審查流程。Jira 完成不會自動通過 UAT，記錄發布決定也不會部署客戶軟體。

## 系統架構

Vue 前端透過同源 API 呼叫 FastAPI。後端核對租戶成員身分與角色權限，保存版本及稽核事件，並同步外部紀錄。AWS 上由 CloudFront 提供 S3 靜態網站，API 請求經 API Gateway 到 Lambda，分析工作由 SQS 排隊處理。

## 技術選型

| 層級 | 技術 |
|---|---|
| 前端 | Vue 3, TypeScript, Vite, Pinia, ECharts |
| API | Python 3.12, FastAPI, Pydantic, SQLAlchemy, Alembic |
| 資料 | PostgreSQL, Aurora PostgreSQL, SQLite（本機） |
| 部署 | Docker Compose, GitHub Actions, AWS SAM |

## 外部整合

以下驗證使用虛構資料，實際連線依工作區設定而定。PM 或管理員首次開啟整合中心時，內建連線會自動同步一次。

| 服務 | 驗證範圍 |
|---|---|
| Jira Cloud | 真實沙箱。驗證 OAuth、建立工單及讀取狀態。 |
| GitHub App | 真實私人儲存庫。驗證唯讀存取與 CI 同步。 |
| Salesforce | 透過隔離環境的官方 SDK 連線至真實 Developer Edition。匯入 1 筆測試案件，重跑未重複建立，兩次轉需求都回傳同一份草稿。客戶與商機尚待驗證。 |
| Confluence | 已透過限定範圍的唯讀授權從 Confluence Cloud 匯入對應規格，重複匯入相同版次仍是同一份文件。 |
| Amazon Bedrock | 已在 AWS 以虛構需求實際呼叫 Nova Lite。 |
| Ollama | 已在隔離開發工作區以本機 Llama 3.2 實際推論。 |
| OpenAI | 已實作介接，實際推論尚待驗證。 |

東京私人工作區已讀取一筆 Salesforce 開發者測試案件及對應的 Confluence 規格。人工核准後，系統為核准版本建立一張 Jira 工單。GitHub App 已同步私人測試庫的 PR 和通過的 CI 結果。業務驗收仍待完成。

## 測試與驗證

[CI 第 36 次執行](https://github.com/Katherine623/specflow-ai/actions/runs/51979200699) · `main` 版本 `37058b8` · 2026-12-27（台北時間） · [本機實測與歷史結果](docs/Portfolio_Evidence.md)

| 檢查 | CI 核實結果 |
|---|---|
| pytest | SQLite 283 項全數通過。PostgreSQL 16 重跑同一套，282 項通過、1 項略過。 |
| pgvector | 19 項全數通過，屬於上述 283 項後端測試的子集。 |
| Vitest | 17 個檔案，50 項通過。 |
| Playwright | 33 個 Chromium 情境通過。 |
| 基礎設施 | 10 項部署測試通過。本機套件另含 2 項 Bedrock 橋接測試。 |

自動化測試涵蓋發布阻擋與簽核規則。另以虛構資料進行沙箱演練，6 項 SIT 案例中 3 項通過、3 項受阻。UAT 流程已演練，正式企業驗收仍待完成。

## 快速開始

安裝 Docker Compose 後，在專案根目錄執行下列指令。

```bash
docker compose up --build
```

開啟 [localhost:5173](http://localhost:5173)，按右上角「登入工作區」，展開「選擇帳號登入」，選 **Meridian Works · Alex Chen（PM）**。預設繁體中文，按地球圖示可切換英文。執行 `docker compose down` 停止服務並保留資料卷。

預設工作區使用虛構資料、規則與內建連線，不需外部帳號。選用外部服務時，將 `.env.example` 複製為 `.env`，停用示範登入，限制 `LIVE_ORG`，私下設定憑證。詳見[連線設定](docs/V1_INTEGRATION_STATUS.md)與 [Windows Jira OAuth](docs/35_Jira_OAuth.md)。

<details>
<summary>選用外部服務的後端設定</summary>

正式工作區需設定 `APP_ENV=production`、`DEMO_LOGIN=false`，並以至少 32 字元的隨機值設定 `ADMIN_TOKEN`。只開啟需要的服務，請勿將密鑰提交到 Git。

| 服務 | 後端環境變數 |
|---|---|
| Jira Cloud | `JIRA_MODE=live`, `JIRA_BASE_URL`, `JIRA_PROJECT_KEY`, `JIRA_EMAIL`, `JIRA_API_TOKEN` |
| GitHub | `GITHUB_READ_ENABLED`, `GITHUB_INSTALLATION_TOKEN`, `GITHUB_REPOSITORIES` |
| Salesforce | `SALESFORCE_READ_ENABLED`, `SALESFORCE_URL`, `SALESFORCE_ACCESS_TOKEN` |
| Confluence | `CONFLUENCE_READ_ENABLED`, `CONFLUENCE_CLOUD_ID`, `CONFLUENCE_TOKEN`, `CONFLUENCE_MEMBER_ID` |
| OpenAI | `AI_MODE=openai`, `OPENAI_API_KEY`, `OPENAI_MODEL` |

Windows 上可用 Jira OAuth 取代信箱與 API 權杖。本機 Ollama 使用 `APP_ENV=development`、`DEMO_LOGIN=false` 和 `AI_MODE=ollama`，需先安裝 `llama3.2:latest`。

</details>

安裝開發相依套件後，在隔離測試環境執行下列指令。

```bash
cd backend && python -m pytest -q
cd ../frontend && npm test && npm run e2e
```

## 文件

- [三分鐘展示](docs/Three_Minute_Demo.md) · [操作手冊](docs/17_User_Manual.md) · [測試報告](docs/V1_TEST_REPORT.md)
- [系統架構](docs/05_System_Architecture.md) · [API](docs/07_API_Specification.md) · [資料庫 ERD](docs/06_Database_ERD.md) · [AWS 部署](docs/27_AWS_Serverless.md)
- [評估方法](docs/10_AI_Evaluation_Plan.md) · [開發紀錄](DEVELOPMENT_STATUS.md)

## 已知限制

現有證據尚不足以證明完整企業導入。模型試跑驗證執行與輸出結構，準確率、節省工時與商業效益仍需獨立評估。
