# SpecFlow AI
AI-Powered Technical Project Management Assistant · TPM 工作區

工作總覽看逾期、阻礙與下一步。需求管理分析客戶原文及變更，專案追蹤整合里程碑、工作、工單與驗收。上方可隨時開啟 AI 助手，右上角帳號選單提供使用指南、設定及進階功能。預設為繁體中文，可切換英文。

[新版操作與測試紀錄](docs/Workday_UX.md) · [改版前後畫面](docs/screenshots/workday/index.html) · [三分鐘中英文展示](docs/Three_Minute_Demo.md) · [產品設計](docs/TPM_Product_Design.md) · [取捨紀錄](docs/Product_Decision_Log.md) · [實測證據](docs/Portfolio_Evidence.md) · [AWS 私人站維護](docs/27_AWS_Serverless.md)

[多案協調與決策操作](docs/29_TPM_Field_Review.md) · [40 份職缺樣本](docs/29a_TPM_Sample.md) · [分批發布試算畫面](docs/screenshots/coordination/batch.png)

本機先開啟[獨立預覽](http://127.0.0.1:5188/)。尚未啟動時依[本機預覽步驟](docs/Workday_UX.md#本機預覽)執行。首次登入會建立本機工作區並載入預先建立的交付資料。工作總覽會顯示目前工作區的風險、待辦與下一步。

使用內建連線時，不需要 Jira、Salesforce、Confluence 或 GitHub 帳號。工作區第一次開啟時，四個系統會自動同步一次，首頁「外部動態」會出現新客訴、規格頁、交期延誤與 CI 失敗。從右上角帳號選單開啟「整合中心」，再對各系統按「立即同步」，可以看到案件更新、規格改版、工單狀態變化與 CI 修復如何反映到需求和專案。這些外部資料由 SpecFlow 內建連線產生，只保存在該工作區，不會寫入外部系統；要連接真實服務，請見下方「內建連線與外部服務」。畫面中的企業、人員、客戶與案件都是預先建立的資料，不代表真實客戶。工單完成後仍須獨立驗收。

一般開發環境使用 `docker compose up --build`，開啟 [工作總覽](http://localhost:5173/)。AWS 站台提供公開空白預覽，只有擁有者能登入私人工作區。推送到 main 且測試和版本核對通過後會[自動部署](docs/27_AWS_Serverless.md#github-自動更新私用站)。詳見[登入與現場展示](docs/27_AWS_Serverless.md#登入與現場展示)。

## 專案交期與發布準備

「專案追蹤」的總覽和「風險與決策」會列出受阻或延遲工作、負責人、後續影響與可能交期。沒有足夠資料時會提示待確認。發布準備由後端統一核對最新版本與整個專案，Jira 完成或開發進度 100% 不能取代 CI、測試及人工驗收。

既有環境先備份並依程序升級至 Alembic `8ea13df409ce`，新增兩個可空的工作預估欄位。正式 GitHub 整合還需設定 `GITHUB_REQUIRED_WORKFLOWS`。若資料庫遷移與線上套件有差異，既有 AWS 部署保護會中止更新。管理員可參閱[既有站台升級程序](docs/27_AWS_Serverless.md#既有站台的交期欄位升級)。

[三分鐘操作與八張畫面](docs/28_Delivery_Review.md) · [API](docs/07_API_Specification.md) · [服務驗證進度](docs/V1_INTEGRATION_STATUS.md)

## 新版從這裡開始

開啟 [登入頁](http://localhost:5173/login)，選「建立工作區」就能從空白組織開始，建立自己的需求、邀請成員、分派任務和追蹤受阻原因。已用內建帳號登入時，請先從右上角登出。參閱[工作區教學](docs/25_Team_Workspace.md)、[AWS 單機部署](docs/26_AWS_Pilot.md)及 [AWS 無伺服器部署](docs/27_AWS_Serverless.md)。

新建立的工作區不含預先建立的資料，請直接建立自己的需求。正式服務、企業驗收與付費模型仍待授權及驗證。

[完整操作指南](docs/V1_COMPLETE_GUIDE.md) · [本機測試](docs/V1_TEST_REPORT.md) · [整合狀態](docs/V1_INTEGRATION_STATUS.md) · [作品集證據](docs/V1_PORTFOLIO_EVIDENCE.md) · [修改清單](docs/V1_CHANGES.md) · [逐項檢核](docs/24_Implementation_Checklist.md)

![工作總覽](docs/screenshots/workday/after-home-1440.png)

從客戶原文到有驗收條件、可回查版本的 Jira 議題。預設使用內建的 SpecFlow 規則引擎與內建工單追蹤，不需要外部帳號。畫面中的企業、使用者、客戶、KPI 與議題都是預先建立的資料。程式不會自動送出 Jira。
## 快速啟動
在 Windows 開啟 Docker Desktop 並使用 Linux 容器。在 specflow-ai 根目錄的 PowerShell 執行
```powershell
docker compose up --build
```
初次需要網路下載映像與套件。若偏好背景執行並開啟瀏覽器，使用 `./start.ps1` 或 `docker compose up --build -d --wait`。Docker Compose 需支援選填 env_file 與 --wait。本機驗證版本為 Compose v5.1.2。
- [產品首頁](http://localhost:5173) 提供工作區登入，也可展開「選擇帳號登入」使用內建帳號，切換企業與四種角色。
- [API 健康檢查](http://localhost:8000/api/health) 及 [Swagger](http://localhost:8000/docs)。
- `docker compose ps` 查服務，`docker compose logs --tail 80 backend` 看啟動問題。一次性 credentials 容器成功退出屬正常。停止用 `docker compose down`，保留 pgdata 和 credentials 兩個具名磁碟區。勿刪除資料或密碼磁碟區。
- 初次啟動自動建立 PostgreSQL、執行 Alembic 與種子資料。既有租戶不重複填入種子。主機只綁定 127.0.0.1，資料庫不公開連接埠。
## 兩分鐘試用
先在登入頁展開「選擇帳號登入」，選任一內建帳號。
1. 選「新增需求 → 套用需求範本 → 部門報表下載權限」，再選「AI 分析需求」。
2. 打開左側原文、右側「原文引用」和「待確認問題」。點「套用建議答覆 → 依答覆重新分析 → 確認」。
3. 編輯需求摘要，按「完成」及「儲存草稿」。比對「AI 原始輸出」或「歷史版本」。
4. 檢查驗收與 Jira 預覽。按「核准需求」並確認，再按「建立 Jira 議題」並確認。重整後可看到 SPEC 開頭的工單編號。
5. [完整操作手冊](docs/17_User_Manual.md) 包含角色、設定、表單、審核、失敗恢復與五個案例。[英文逐字稿](docs/18_Demo_Script.md) 含按鍵和時間。[測試與追溯](docs/13_Requirements_Traceability_Matrix.md) 涵蓋各版驗收條件。
## 內建連線與外部服務
沒有 .env 時，本機可建立工作區，也可用內建帳號登入。登入令牌保存在目前的瀏覽器分頁。內建帳號可自由切換身分，只適合本機使用，請勿對外開放。
在授權後才啟用外部服務，真實 AI 會傳送需求資料並可能計費，Live Jira 確認會寫入指定專案。對機密建議使用非同步目錄下的獨立部署或受管密鑰。本工作區位於 OneDrive，.gitignore 不能阻止同步。不要將金鑰寫入程式碼、Git 或前端。
1. 用獨立部署目錄和新資料庫，避免混用內建帳號。複製 .env.example 為 .env。設定 `APP_ENV=production`、`DEMO_LOGIN=false`、`ORG_NAME` 和 `ADMIN_TOKEN`。`ADMIN_TOKEN` 需至少 32 字元的隨機值，請由密碼管理器產生及保管。正式模式停用內建帳號，首次會建立 primary 組織與 Admin。以 Access token 換發 12 小時的登入，再由 Admin 邀請成員。
2. OpenAI 使用 `AI_MODE=openai`、`OPENAI_API_KEY`、`OPENAI_MODEL`。請選帳號可使用且支援 Responses 和 Structured Outputs 的模型，不預設模型。移除 `AI_MODE` 即可切回內建規則引擎。
3. Jira 可選用 [Windows 本機 OAuth 自動換發](docs/35_Jira_OAuth.md)。沿用 API Token 時，使用 JIRA_MODE=live，設定 JIRA_BASE_URL（https 開頭的站點根網址，限 *.atlassian.net）、JIRA_EMAIL、JIRA_API_TOKEN、JIRA_PROJECT_KEY。預設使用 Task、Medium 進行測試。建單前會驗證所選類型、權限、必要欄位與 priority。自訂必填欄位無法映射時會擋下。移除 `JIRA_MODE` 即可切回內建工單追蹤。
4. Salesforce（客訴案件與客戶）、Confluence（規格頁）與 GitHub（PR 與 CI）提供唯讀連線，在 .env 設定對應的 `*_READ_ENABLED=true` 與金鑰，欄位列在 [.env.example](.env.example)。
5. 再執行 `docker compose up --build -d --wait` 並重新登入，在設定頁檢查 AI 與 Jira 的實際模式及連線。各服務獨立切換，只有正式模式下主要工作區（primary）的一般成員會使用外部服務。缺少必要憑證時，Jira 改用內建工單追蹤，AI 分析顯示未啟用，Salesforce、Confluence、GitHub 維持未連線。外部請求失敗時不會假裝成功。要回到內建設定，移開 .env 後重啟即可。
6. API 由 [OpenAI Structured Outputs 文件](https://developers.openai.com/api/docs/guides/structured-outputs) 與 [Atlassian Jira Cloud v3](https://developer.atlassian.com/cloud/jira/platform/rest/v3/api-group-issues/) 設計。[API 規格](docs/07_API_Specification.md) 含連線與對帳依據。正式 SaaS 試點前仍須強化企業認證、憑證輪替、租戶級配置、TLS、資料保留與監控。
## Sprint 7–8 交付追蹤
- 既有環境請先備份 PostgreSQL。執行 `docker compose up --build -d --wait` 會套用 Alembic 並為已建單版本補快照。沿用原有資料庫與 volumes，不需清空資料。
- 在 [需求清單](http://localhost:5173/requirements) 選「開發中」或「已逾期」，點列尾的詳情按鈕查看 Jira。使用 PM 或 Admin 到「整合中心」對 Jira 按「立即同步」，會接著自動同步產生的交期延誤，依序出現受阻、測試中、完成與重新開啟，再到需求的「活動時間軸」核對轉換。這些操作會在本機新增同步紀錄。
- 清單預設顯示最近成功建單的版本。需求審核、Jira 開發和使用者驗收各自判讀。背景工作預設每 15 分鐘讀取，每次更新清單按重新整理即可查看新快照。外部 Jira 讀取及 Webhook 預設關閉。
- 在根目錄執行 `docker compose exec -T backend python -m app.jira_probe` 可離線檢查。詳見[操作手冊](docs/17_User_Manual.md)、[唯讀沙箱驗證](docs/21_Jira_Delivery.md)及[本次檔案清單](docs/22_Sprint_7_8_Changes.md)。
## 專案與分工
|目錄|技術與選擇|
|---|---|
|frontend/src|Vue 3、TypeScript、Vite 加快表單迭代，Pinia / Router 管理身分、語言和路由。Tailwind、Lucide 統一樣式，Apache ECharts 產生圖表。Nginx 提供 SPA 與同源 API 代理。|
|backend/app|Python 3.12、FastAPI、Pydantic 共用 API 和 AI 驗證。SQLAlchemy / Alembic 管理可遷移的資料庫，PostgreSQL 支援交易、列鎖及唯一約束。|
|backend/evaluation|獨立 CLI，30 筆附預期字詞的評估案例。[評估結果 CSV](backend/reports/mock.csv) 與[原始輸出](backend/reports/mock-raw.json)分檔。|
|docs|[架構](docs/05_System_Architecture.md)、[ERD](docs/06_Database_ERD.md)、[技術取捨與替代方案](docs/09_Technical_Decision_Log.md)、[評估方法](docs/10_AI_Evaluation_Plan.md) 與其他 PM 文件。|
|.github/workflows|推送或建立 PR 時執行 lint、單元與整合、Chromium、建置與 Docker 驗證。[查看 GitHub Actions](https://github.com/Katherine623/specflow-ai/actions)。|
## 原生開發與測試
本機已驗證 Python 3.12、Node 22 與 npm。原生環境需要後端虛擬環境與 npm 套件。若要同時啟動原生開發伺服器，先停止同埠 Compose。以下命令在根目錄開始。
```powershell
Set-Location backend
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.lock
.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\alembic.exe check
.\.venv\Scripts\ruff.exe check .
.\.venv\Scripts\ruff.exe format --check .
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m evaluation.run
Set-Location ../frontend
npm.cmd ci
npx.cmd playwright install chromium
npm.cmd run lint
npx.cmd vue-tsc --noEmit
npm.cmd test
npm.cmd run build
npm.cmd run e2e
```
Windows 建立虛擬環境亦可使用 uv venv --python 3.12 與 uv pip install -r requirements.lock。原生預設 backend/specflow.db，請使用 Alembic 建表。另開終端機於 backend 執行 `.\.venv\Scripts\python.exe -m app.seed`，接著執行 `.\.venv\Scripts\python.exe -m uvicorn app.main:app --port 8000`。前端從 frontend 執行 `npm.cmd run dev`。Playwright 另開 5174、8010 使用隔離暫存資料庫。未設定 OpenAI 或 Jira 金鑰也能跑完整套測試。
### 在 Compose 驗證 PostgreSQL
根目錄執行，第一條只在測試庫尚未存在時使用。專用資料庫會累積測試資料，請勿將 TEST_DATABASE_URL 指到展示庫或企業資料庫。
```powershell
docker compose exec -T db createdb -U specflow specflow_test
docker compose exec -T backend sh -c 'export TEST_DATABASE_URL=postgresql+psycopg://specflow:$(cat /keys/postgres)@db/specflow_test && python -m pytest -q -p no:cacheprovider'
docker compose exec -T backend alembic check
```
## 驗證邊界
[進度](DEVELOPMENT_STATUS.md) 與 [SIT](docs/11_SIT_Test_Plan.md) 記錄已執行測試。內建規則引擎依主題產生待確認問題與驗收情境，無法驗證客戶回答的真實性；評估報告屬回歸檢查，不能當作 AI 品質證據。語義品質、OpenAI 真實延遲與費用、企業 Jira 寫入、正式 UAT、異地備援、雲端與商業成果均待驗證。

## 實際畫面
[交付清單](docs/screenshots/delivery.png) · [手機交付清單](docs/screenshots/delivery-mobile.png) · [儀表板](docs/screenshots/dashboard.png) · [平板新增需求](docs/screenshots/new-tablet.png) · [左右審查](docs/screenshots/review.png)

![SpecFlow AI Dashboard](docs/screenshots/dashboard.png)

### 私人站的 AI 操作

打開「AI 助手」輸入問題，可直接查工作區，或按「詢問 Bedrock」查看將送出的內容。選「確認送出這一次」後才會產生付費推論。首頁的今日優先事項、專案風險及交期、需求變更、追問信、測試案例與雙語週報也有相同操作。工作區仍可使用原有規則整理資料。詳見[部署與費用](docs/27_AWS_Serverless.md)與[API](docs/07_API_Specification.md)。

### 隔離工作區的本機分析

已安裝 Ollama 且已有本機模型 `llama3.2:latest` 時，可在本機開發後端設定 `APP_ENV=development`、`DEMO_LOGIN=false`、`AI_MODE=ollama`，並核對 `LIVE_ORG` 為指定工作區。只呼叫同一台電腦的 `127.0.0.1:11434`，不會自動下載模型。需求標題、原文和補充答覆交由本機模型分析。模型執行失敗時保留原始需求，須修正後重新分析。此選項僅用於需求分析，正式 AWS 持續沿用原設定。
