# SpecFlow AI 測試報告

## 2026-12-27 · 最新驗證

[GitHub Actions Run #36](https://github.com/Katherine623/specflow-ai/actions/runs/51979200699) · `main` · `37058b8`。執行於 2026-12-27 01:00–01:07（台北時間，UTC 為 2026-12-26 17:00–17:07）。測試與私人站部署均成功。

| 測試範圍 | CI 第 36 次執行 | 同版本本機重跑 |
|---|---|---|
| pytest · SQLite | 283 通過 | 283 通過 |
| pytest · PostgreSQL 16 | 282 通過、1 略過 | 283 通過 |
| pgvector · 後端子集 | 19 通過 | 19 通過 |
| Vitest | 17 個檔案，50 通過 | 17 個檔案，50 通過 |
| Playwright · Chromium | 33 通過 | 33 通過 |
| 基礎設施 | 10 項部署測試通過 | 12 項通過，含 10 項部署測試及 2 項 Bedrock 橋接測試 |

本機重跑日期同為 2026-12-27。SQLite 與 PostgreSQL 使用相同的 283 個 pytest 案例。[pgvector 步驟](../backend/tests/test_rc.py)只重跑其中 19 項。跨資料庫、子集和本機重跑均不累加。

### 日誌核對方式與限制

- 在 [CI 工作流程](../.github/workflows/ci.yml)的 `test` 工作中，依序核對 `Backend and migrations`、`Frontend and Chromium`、`Compose and PostgreSQL`、`PostgreSQL vector search` 及 `Test release guards`。
- 三次 pytest 執行各有 1 則警告。PostgreSQL 容器的原始日誌未列出略過的案例名稱或原因，無法由摘要確認。保留該次略過紀錄，即使本機重跑全數通過。
- CI 的 unittest 指令只執行 [test_deploy.py](../infra/test_deploy.py)。本機另跑 [test_bedrock_bridge.py](../infra/test_bedrock_bridge.py)。封裝檢查與部署作業不計入測試數。
- 真實沙箱串接另見[作品實測證據](Portfolio_Evidence.md)。2026-12-26 報表需求第 6 版的 6 項 SIT 中，3 項通過、3 項受阻。測試角色已演練 UAT，正式企業使用者尚未簽核。

## 歷史紀錄 · 2026-12-26 核對 · 程式版本 480b5ae

[2026-12-23 主分支執行紀錄](https://github.com/Katherine623/specflow-ai/actions/runs/51292049166) 顯示 SQLite 270 項通過，PostgreSQL 同一套 269 項通過、1 項略過，另重跑 pgvector 子集 19 項通過。Vitest 48 項、Playwright 33 項通過。部署保護 10 項在 CI 通過，2026-12-26 本機以 `f2f6fd7` 另加 Bedrock 橋接 2 項，合計 12 項通過。詳見[測試範圍及整合證據](Portfolio_Evidence.md)。

## 歷史報告 · 1.0.0-rc.1

2026-12-20，Windows、Docker Desktop、Python 3.12、Chromium。原始提交 b33692a。先在未修改工作區執行回歸，再於隔離庫驗證候選版。所有上游 HTTP 契約均為攔截、替身或本機情境。測試帳號的簽核僅供功能驗證。

## 加入工作區前的候選版測試

|檢查|修改前|候選版結果|
|---|---|---|
|pytest · 隔離 SQLite|30 通過|48 通過|
|pytest · PostgreSQL 16 標準版|30 通過|48 通過，與 SQLite 為同一套測試|
|pytest · PostgreSQL 16 + pgvector|未測|18 個 RC 測試通過，為上述測試的子集|
|Vitest|8 通過|12 通過，3 個測試檔|
|Playwright Chromium|11 通過|15 通過，原 11 項均保留|
|Ruff check、format --check|通過|通過，49 個受檢檔案|
|ESLint、vue-tsc --noEmit、正式建置|通過|通過，另建置 Docker 前端|
|Alembic upgrade head、check|原版通過|SQLite、PostgreSQL、pgvector 隔離庫通過，現有 Compose 庫亦無待產生變更|
|Compose、健康檢查|開發版通過|開發、測試、正式版結構檢查通過。本機開發服務已重建並回傳 ok，OpenAPI 版本 1.0.0-rc.1|
|機密與依賴邊界|未獨立計數|uv pip check 44 個相容，npm ls --depth=0 正常。僅相依結構檢查，未做完整漏洞掃描|
|AWS 參考範本|未測|cfn-lint 本機通過，未部署|
|合成評估|原有 30 筆|原 30 筆另行重跑，新增 100 筆逐筆重跑預測一致。見 [評估報告](10_AI_Evaluation_Plan.md)|

## 問題與回歸結果

- 在空白 E2E 庫初始化時補載入新表，修正首次啟動缺表。先前新提交會再次提議舊 SHA，改成按已知 PR 和版本比對。旗艦案例現可確認固定提交、完成複測及人工驗收。
- 導覽搜尋與需求搜尋原先產生相同搜尋欄角色，舊測試有兩項失敗。修正欄位識別後保留原驗收條件，兩項均通過。修正跨需求測試案例的來源連結時，影響分析漏引入 select，Ruff 與兩項後端測試抓到問題。補正並以新服務重跑通過。
- 證據檢查包含過期、未確認、改版、不同工作流程失敗、GitHub 同步失敗、Jira 未完成、缺陷未結及 UAT 重簽。實際 UI 測試確認 Done 仍未就緒，直到 SIT 和 UAT 簽核才可記錄發版。報表測試以 Chromium 列印媒體產生 PDF 位元流、檢查內容區與檔頭，另驗證 Excel、CSV 檔名及報表無資料。
- 30 張 Chromium 截圖，含 25 個桌面路徑、英文平板管理報表及四張 390px 手機畫面。檢查畫面、頁面錯誤與水平溢位。修正側欄圖示、手機矩陣編號換行後重拍。各測試依業務流程跨 Sprint 執行，共用元件有 Vitest，未將每個操作按鈕逐一獨立自動化。
- [示範中心](screenshots/v1-demo.png) · [GitHub](screenshots/v1-github.png) · [變更影響](screenshots/v1-impact.png) · [手機矩陣](screenshots/v1-trace_390.png) · [手機會議](screenshots/v1-meetings_390.png) · [報表](screenshots/v1-reports.png) · [英文平板](screenshots/v1-reports_820_en.png) · [深色手機](screenshots/v1-reports_390_dark.png) · [評估](screenshots/v1-evaluation.png)

## 資料完整性與還原

開發前在 DB 容器建立 pg_dump 自訂格式備份。還原於斷網、使用記憶體暫存的全新 PostgreSQL 16，依主鍵和列摘要對照四張核心表。原 162 筆需求、338 個版本、49 張工單、96 筆核准全部仍在，沒有缺漏。基準後 REQ-0153 更新為 Jira Created，新增一筆核准和一張 Mock 工單。稽核時間為台北 22:23–22:24，早於 RC 容器升級。比對當時共 162、338、50、97 筆。保留這些變動，未覆蓋還原開發庫。兩個既有具名 volumes 均保留。這是四表與還原可用性驗證，並未量測災難復原時間。

## 狀態與復現

從專案根目錄執行，前置安裝見 [README](../README.md)。不要把 TEST_DATABASE_URL 指向開發或正式資料庫。

```powershell
Push-Location backend
.\.venv\Scripts\ruff.exe check .
.\.venv\Scripts\ruff.exe format --check .
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m evaluation.run --mode mock --out ../.local/v02-eval
.\.venv\Scripts\python.exe -m evaluation.rc
Pop-Location
Push-Location frontend
npm.cmd run lint
npx.cmd vue-tsc --noEmit
npm.cmd test
npm.cmd run build
npm.cmd run e2e
Pop-Location
docker compose config --quiet
docker compose -f docker-compose.yml -f compose.test.yml config --quiet
docker compose -f docker-compose.yml -f compose.production.yml config --quiet
docker compose exec -T backend alembic check
docker compose exec -T backend python -m app.jira_probe
uvx --from cfn-lint cfn-lint infra/aws-rc.yaml
```

PostgreSQL 測試請建立全新的空白測試庫，先移除測試程序中的 DB_PASSWORD_FILE，將 DATABASE_URL 和 TEST_DATABASE_URL 指向同一隔離連線，執行 alembic upgrade head、alembic check、python -m pytest -q。向量版使用 pgvector/pgvector:pg16 與 CREATE EXTENSION vector，開啟 PGVECTOR_ENABLED=true 後執行 tests/test_rc.py。參考 [CI 定義](../.github/workflows/ci.yml)，本次沒有觸發遠端 CI。

提醒包含 Starlette TestClient 的 httpx 棄用訊息與 Node 色彩環境變數。未驗證外部 API、外部 Webhook、真人 UAT、模型及人工評估、真實裝置與讀屏、負載、異地復原、正式 Compose 啟動及 AWS 部署。

## 工作區及 AWS 私用部署包增量驗證

|實測範圍|結果|
|---|---|
|pytest|隔離 SQLite 50 項通過，PostgreSQL 16 同一套 50 項通過。上方 pgvector 子集僅代表先前候選版。|
|前端|Vitest 12 項、Playwright Chromium 16 項通過。新增雙帳號協作、任務狀態與手機版操作。|
|品質與建置|Ruff、ESLint、TypeScript、前端正式建置通過。|
|部署|東京區兩份範本 cfn-lint、私用 Compose config、安裝腳本語法與實際封裝檔校驗通過。隔離 Docker 網路以 PostgreSQL 驗證正式設定、登入、停用示範、動態連接埠、靜態資產、前端路由及健康檢查。|

另以私用 Compose 設定在隔離網路重跑，測試時移除對外埠並用記憶體暫存 PostgreSQL。啟動後健康檢查通過，Alembic 無待套用差異。重啟應用容器後，管理員仍可登入，示範與自助註冊維持停用。此項沒有重啟資料庫或驗證磁碟還原。

已完成 AWS 身分與主機清單唯讀檢查，雲端主機建立、安裝、SSH 連線、實際計費和還原仍待驗證。

## 無伺服器增量驗證

2026-12-21。本機回歸基準為 pytest 50 項與 Vitest 12 項。修改後 SQLite 及 PostgreSQL 16 各 57 項通過，Vitest 12 項通過，原有 Chromium 16 項及另外啟用本機背景分析的 1 項通過。新增瀏覽器案例控制首次讀取狀態以驗證更新，使用真實本機 API 取得最後結果。Starlette 與 Mangum 各有一項棄用提示。

Ruff、ESLint、TypeScript、正式建置與 Compose 檢查通過。AWS SAM CLI 及 cfn-lint 本機驗證通過。以 AWS 官方 Python 3.12 映像執行實際 ZIP、兩次 Alembic 遷移、資料庫角色隔離及事件處理。AWS 服務由替身取代，測試範圍及尚待驗證項目見[試點程序](27_AWS_Serverless.md)。
