# SpecFlow AI 作品實測證據

## 2026-12-27 · 最新驗證摘要

[GitHub Actions Run #36](https://github.com/Katherine623/specflow-ai/actions/runs/51979200699) · `main` · `37058b8`。執行於 2026-12-27 01:00–01:07（台北時間，UTC 為 2026-12-26 17:00–17:07）。測試與私人站部署均成功。

| 測試範圍 | CI 第 36 次執行 | 同版本本機重跑 |
|---|---|---|
| pytest · SQLite | 283 通過 | 283 通過 |
| pytest · PostgreSQL 16 | 282 通過、1 略過 | 283 通過 |
| pgvector · 後端子集 | 19 通過 | 19 通過 |
| Vitest | 17 個檔案，50 通過 | 17 個檔案，50 通過 |
| Playwright · Chromium | 33 通過 | 33 通過 |
| 基礎設施 | 10 項部署測試通過 | 12 項通過，含 10 項部署測試及 2 項 Bedrock 橋接測試 |

同一套後端測試共 283 項。資料庫重跑、pgvector 子集與本機複測不累加。本機紀錄取自 2026-12-27 的隔離環境，詳見[測試報告](V1_TEST_REPORT.md)。

## 可引用的專案摘要

以 Vue 3、FastAPI 與 PostgreSQL 建置多租戶需求與交付管理平台，透過 GitHub Actions 部署至 AWS 私人站。以 283 項後端測試、50 項前端測試及 33 個 Chromium 情境驗證交付流程。在隔離環境串接 Salesforce、Confluence、Jira Cloud 與 GitHub App，追蹤同一版需求的核准、建單與 CI 結果。正式企業 UAT 仍待完成。

## 2026-12-26 晚間 · 私人站隔離環境 · 需求第 6 版

擁有者已確認測試 PR 與第 6 版的關聯。在無網路容器中以該提交重新執行 13 項回歸和 5 項額外檢查，結果均通過。6 個 SIT 案例中，主管匯出、空部門與內容驗證通過。權限、例外和整合仍需實際報表介面的登入及錯誤顯示證據。尚未簽核 SIT 或 UAT。

東京 AWS 以專用 OAuth 連線讀回一筆 Salesforce Developer Edition 案件與對應 Confluence Cloud 規格。Jira、Confluence、Salesforce 均完成換發後實讀。GitHub App 以唯讀安裝權杖取得私人測試庫 PR 及 CI 結果。未登入查詢案件、整合中心、帳號與取得工作階段皆回傳 HTTP 401。

同一測試需求第 6 版經人工核准後建立 Jira 工單。用版本標記查詢得到唯一結果。測試 PR 的 GitHub Actions 執行 13 項測試並通過，屬私人測試庫，另計於 SpecFlow 自動化套件之外。測試採虛構業務資料。網站在未完成 SIT 與 UAT 時顯示發版缺口。未取得企業客戶簽核，也未發布測試 PR。

## 歷史驗證 · 2026-12-23 CI 與 2026-12-26 本機重跑

核對日期為 2026-12-26。[2026-12-23 主分支 CI](https://github.com/Katherine623/specflow-ai/actions/runs/51292049166) 的程式版本為 `480b5ae`。後續至 `f2f6fd7` 的三筆提交只更動 README 和首頁圖片。以下統計按測試套件列出，資料庫重跑與子集不累加。

| 類別 | 已核實結果 | 判讀 |
|---|---|---|
| pytest | SQLite 270 通過，PostgreSQL 16 容器 269 通過、1 略過 | 共 270 個案例。容器只打包後端，缺少前端 Nginx 設定時，[安全標頭案例](../backend/tests/test_security.py) 會略過。CI 摘要沒有列出略過案例名稱，此原因依程式與建置範圍判讀。 |
| pgvector | PostgreSQL 16 上 19 通過 | 只重跑 [RC 子集](../backend/tests/test_rc.py) |
| Vitest | 17 個檔案，48 通過 | 元件與前端邏輯 |
| Playwright | Chromium 33 通過 | 瀏覽器自動化，沒有真人簽核 |
| 基礎設施 | 本機 12 通過 | 2026-12-26 使用 `f2f6fd7` 重跑部署保護 10 項和 Bedrock 橋接 2 項。CI 的 unittest 步驟只跑前 10 項。Lambda 套件檢查另列，不加一項。 |

[工作流程](../.github/workflows/ci.yml) 另有 Ruff、ESLint、TypeScript、建置、遷移及部署檢查。從根目錄可分別執行以下兩組本機測試，不會發布網站。

```bash
python -m unittest discover -s infra -p test_deploy.py
python -m unittest discover -s infra -p test_bedrock_bridge.py
```

## 歷史整合驗證 · 2026-12-22 至 26 日（私人站驗證前）

- **真實整合**　2026-12-22 至 23 日，以同一筆虛構報表需求，在隔離工作區用 Ollama 的 Llama 3.2 實際推論。首次輸出驗證失敗，修正後成功。第 3 版經人工核准並另行確認後，在 Jira Cloud 測試專案建立工單。OAuth 已核對專案權限與讀取。GitHub App 曾同步私人庫的 Actions 結果並核對同一提交。建分支與 PR 使用另外授權的開發者身分，App 維持唯讀。私人證據不隨專案公開。
- **SIT**　已驗證個別系統交換與部分阻擋路徑。當時報表需求的 PR 測試出現失敗，另一筆需求後續通過的 CI 無法代替原版本的證據。尚不能宣稱同一版本已走完整個跨系統交付流程。
- **模型**　2026-12-22 東京 Bedrock Nova Lite 以虛構輸入試跑，11 次回應通過結構檢查。這項紀錄只驗證推論與格式。OpenAI 實機結果待驗證。詳見[開發紀錄](../DEVELOPMENT_STATUS.md)。
- **Salesforce 實際串接**　2026-12-26 於獨立 Developer Edition 透過 OAuth 與 Salesforce 官方 SDK 建立並讀回一筆虛構權限案件。隔離版 SpecFlow 的 Live 案件同步首次讀取 1 筆、異動 1 筆，再次完整同步讀取 1 筆、異動 0 筆，查詢本機記錄為 1 筆。對同一案件連續兩次執行轉需求，皆取得相同草稿識別碼。Chromium 已核對案件及草稿畫面。測試限定該案件。這次只驗證本機 SDK 轉接。晚間的 AWS 私人站 OAuth 讀取另列於上方，一般存取權杖部署、客戶或商機讀取仍待驗證。
- **Confluence**　2026-12-26 在獨立 Confluence Cloud 工作區建立規格，使用限定範圍的唯讀權杖經官方 API 取得第 1 版，核對同一 Salesforce 案件編號與三條驗收條件。隔離版 SpecFlow 連續兩次匯入皆回傳相同文件識別碼及版次。已用 Chromium 驗證案件、需求草稿與知識庫頁面。兩筆來源靠案件編號人工對照，沒有自動跨系統配對。
- **驗收**　測試角色演練 SIT、UAT 簽核及發布阻擋。人工核准需求、測試角色簽核及正式企業使用者驗收是三種不同證據。企業 UAT、準確率、節省工時及商業效益均待驗證。

## 歷史紀錄

2026-12-23 的本機改版紀錄曾記載兩種資料庫各通過 270 項。該紀錄與上方容器 CI 的環境不同，無法從 CI 重建當時的本機輸出。舊版的雲端資源、入口與效能觀察限於當時環境。

以下為 2026-12-21 TPM Phase 8 版本。SQLite 和 PostgreSQL 各跑同一套 63 項 pytest，Vitest 15 項、Playwright 20 項。當時未實測 Jira OAuth 或 GitHub App。

### 可展示成果

- [桌機工作總覽](screenshots/tpm-aws-home.png)使用資料庫內的需求及兩個有前後關係的工作，顯示工作負責人和專案負責人。
- [變更評估](screenshots/tpm-aws-change.png)顯示客戶原文、七天補充條件、相關工作及尚無 GitHub 關聯的狀態。
- [手機專案追蹤](screenshots/tpm-aws-project-mobile.png)可查看專案計畫、開發分母、驗收與下一步。
- [雙語週報 PDF](screenshots/tpm-weekly.pdf)由正式發布的示範站生成草稿，再由 Chromium 列印。週報保留使用者輸入的原文和證據時間。
- [三分鐘中英文展示腳本](Three_Minute_Demo.md)供排練。

### 當時的系統檢查

| 項目 | 實測結果 |
|---|---|
| 資料庫升級 | Alembic upgrade、check 通過，舊環境前後保留 168 筆需求、344 筆版本、50 筆工單、97 筆核准 |
| 瀏覽器檢查 | 29 個已登入頁面 × 1440×900、1280×720、768×1024、390×844。116 次檢查未偵測到空白頁、文件超寬、空連結或主控台錯誤，另抽看主要頁面截圖 |
| 雲端實測 | CloudFormation、Lambda、SQS、Aurora PostgreSQL 17.9、S3、CloudFront、API Gateway。兩個獨立瀏覽器工作階段讀回同一筆示範需求。第二個示範組織提交分析，收到 202 並更新版本 |
| 存取限制 | CloudFront 提供公開登入入口，未登入只回傳 owner-lock 狀態；工作區資料仍由擁有者 Cookie、會員角色和租戶隔離保護。匿名 S3 與直接 API 實測回 403，跨租戶查詢回 404 |

本機重跑請依 README 的環境說明，後端執行 `python -m pytest -q`、`ruff check .`、`ruff format --check .`。前端執行 `npm test`、`npm run lint`、`npm run build`、`npm run e2e`。資料庫驗證請使用隔離測試庫，勿將測試連到示範站。打包與 ZIP 測試見 [AWS 文件](27_AWS_Serverless.md)。

### 使用者路徑

以 AWS 已登入且已載入案例的首頁作為起點，使用 Chromium 逐一點擊並驗證目標畫面。已逾期篩選 1 次，開啟變更分析 2 次，專案內展開驗收清單 3 次，週報預覽 1 次。此處僅計到達操作入口，填寫、確認及實際簽核另計。首次載入一次約 19.5 秒，隨後一次約 1.8 秒，包含瀏覽器與網路時間。CPU、快取及資料庫暫停狀態都會影響，無服務等級保證。
