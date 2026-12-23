# SpecFlow AI 開發進度
## Sprint 0 · 規格與架構
已檢查空白工作區，建立獨立 Git 目錄及保存規格。Windows / Python 3.12.6 / Node 22.19 / Docker Desktop。外部 API 與企業 UAT 待驗證。
完成架構、頁面規劃與 ERD。實測原檔及 SPEC SHA-256 一致，Docker 引擎可用。尚無可執行服務，下一步建置遷移與身分權限。

## Sprint 1 · 平台與權限
- 已完成｜登入、兩租戶四角色、Admin 管理、19 表遷移
- 實測｜Alembic upgrade / check 與 2 項 pytest 通過，已修正 Windows 暫存檔鎖定
- 未完與已知問題｜Starlette 測試用戶端有相依套件棄用提示。正式身分整合待驗證
- 下一步｜需求 CRUD、版本及指標

## Sprint 2 · 需求與儀表板 API
- 已完成｜草稿、快照、篩選排序、回饋、7 KPI 與圖表資料
- 實測｜3 項 pytest 通過，包含資料庫總數比對與跨租戶 404
- 未完與已知問題｜畫面與 PostgreSQL 實測待後續整合；大量資料時需精簡統計查詢
- 下一步｜建立分析 Schema 與 Mock / OpenAI

## Sprint 3 · AI 分析
- 已完成｜12 個區塊、5 案例、版本化提示詞、Responses API、原文引用、重新分析
- 實測｜9 項 pytest 通過，含五案例、失敗保留、封鎖核准、版本與原始輸出
- 未完與已知問題｜Mock 是規則樣板，無真實模型品質證據。OpenAI 線上待驗證
- 下一步｜人工審核與 Jira 對帳

## Sprint 4 · 審核與 Jira
- 已完成｜審核、修改失效、版本、預覽、明確確認、唯一意圖、稽核及對帳
- 實測｜14 項 pytest 通過，涵蓋五種 Jira Mock 情境
- 未完與已知問題｜Live 僅按官方文件實作，企業專案自訂欄位、權限及真實寫入待驗證
- 下一步｜整合前端與資料庫，執行評估及 E2E

## Sprint 5 · 品質評估與端對端驗收
- 已完成｜完成主畫面、雙語、設定、30 筆標準案例、CSV 匯出與隔離測試
- 實測｜SQLite pytest 19 項，初次 PostgreSQL 14 項，Vitest 4 項，Chromium 8 組（20 AC 與五案例），Ruff、ESLint、建置通過。Mock 評估 30 筆
- 未完與已知問題｜Live 僅用本機 SDK transport 與 metadata fixture。人工評分與 UAT 未執行
- 下一步｜Compose 整套驗證、文件、回歸及版面確認

## Sprint 6 · 本機展示與交付
- 已完成｜20 份 PM 文件、英文示範稿、繁中字型、桌機平板檢查、Docker 完整串接、Mock v2 五案例驗收情境、CI 定義
- 實測｜兩次 Docker Compose 建置與啟動、Swagger 200、代理健康檢查、Docker UI 建立 MOCK-0154-4 並在 PostgreSQL 核對僅一次嘗試。兩組織各 7 KPI 逐一對 SQL 一致。v2 SQLite / PostgreSQL 各 19 項 pytest、Vitest 4、Chromium 8 組含 20 AC、30 筆 Mock 評估均完成。兩種資料庫 Alembic check、Ruff、ESLint、vue-tsc 與 Vite 皆通過。獨立 production 設定檢查 Demo 403、Admin 登入、角色調整、Provider 缺金鑰回退與 Jira 停用
- 未完與已知問題｜未執行付費 OpenAI、真實 Jira、企業 UAT、GitHub Actions 遠端、AWS、復原演練與真人效益評估。部分前端套件與後端 TestClient 有棄用警告；未實作完整金鑰輪替或企業 SSO。示範資料保留舊版模型結果，新增分析使用 mock-rules-v2
- 下一步｜取得實際企業授權後進行測試專案驗證與人工評估。後續更新棄用依賴及加強身分與營運控制

## Sprint 7 · Jira 唯讀交付同步
- 已完成｜基於 aa87926 增量擴充，新增 4 表、2 個 Alembic revision、欄位讀取、手動與定期同步、簽章 Webhook、重試、限流、歷史及對帳。既有建單不受開發狀態影響。
- 實測｜基準 SQLite / PostgreSQL 各 19、Vitest 4、Playwright 8。現有資料升級至 78bd670f2a43，49 筆工單完成快照初始化。Docker 時鐘回退曾造成重試紀錄排序錯誤，改用每工單序號，重跑 SQLite / PostgreSQL 各 27 項通過。
- 未完與已知問題｜僅以本機 HTTP transport 測試 Live 讀取契約；未連線真實沙箱、未公開 Webhook。
- 下一步｜Sprint 8 清單、側欄、分頁、驗收與文件。

## Sprint 8 · 需求清單、交付詳情與時間軸 · 0.2.0
- 已完成｜保留原審核入口、建單與建單對帳，擴充六項快速篩選、會員欄位偏好、側欄、五分頁、多版本工單與活動時間軸。Jira Done 保持 UAT 待驗證。新增十種 Mock 情境與可離線執行的沙箱檢查。詳見[操作手冊](docs/17_User_Manual.md)與[修改清單](docs/22_Sprint_7_8_Changes.md)。
- 實測｜SQLite 與 PostgreSQL 各 30 項、Vitest 8 項、Chromium 11 組，含原 20 項 AC。Ruff、ESLint、TypeScript、正式建置、Compose、Alembic 與 Mock 檢查通過。Docker 觀察到 49 筆背景讀取。原 162 筆需求、338 個版本、49 筆工單、96 筆核准的整表內容比對一致，保留兩個 volumes。見 [SIT](docs/11_SIT_Test_Plan.md)。
- 未完與已知問題｜Live 以本機模擬 HTTP 驗證，未接真實 Jira、公開接收端或付費服務，未做真人 UAT 或上線壓測。追蹤已連結工單與實際讀到的狀態，未匯入完整遠端歷史。TestClient 有相依套件棄用提醒。
- 下一步｜獲授權後依[沙箱程序](docs/21_Jira_Delivery.md)核對唯讀權限、客製狀態與事件，安排[人工驗收](docs/12_UAT_Test_Plan.md)。再評估佇列監控、留存期限與獨立的 UAT 簽核。

## v1.0 RC · Sprint 9–20
基線 b33692a，開始時無待提交變更，保留使用者程式與 Docker volumes。先讀取規格、文件、應用、建置與 CI 檔案並備份 PostgreSQL。修改前 SQLite 30、PostgreSQL 30、Vitest 8、Playwright 11 組通過。Ruff、ESLint、vue-tsc、正式建置、專用測試庫 Alembic check 通過。已知提醒為 TestClient 的 httpx 棄用警示及 Node 色彩環境變數。進度見 [總表](docs/23_V1_Master_Plan.md) 與 [檢核](docs/24_Implementation_Checklist.md)。續作先查 git status，在 backend 以虛擬環境執行 python -m pytest -q，在 frontend 依 README 執行 npm.cmd test 與 npm.cmd run e2e。未授權遠端寫入、推送、付費或公開部署。

### RC 開發檢查點
已增量建置 S9–19 的後端路由、18 張資料表及 Vue 頁面。S20 的 100 筆合成標註集、示範入口、限流及結構化日誌已加入。隔離 SQLite 與 PostgreSQL 16 加 vector 擴充各 13 項新測試已通過，另有 Demo 載入測試。瀏覽器首次巡覽 18 頁及 5 種額外裝置設定，手機版篩選待複查。旗艦流程發現舊 SHA 重複提議，修正後重跑。尚需完成整套測試、部署文件和差異核對。測試套件為 backend/tests/test_rc.py、frontend/e2e/rc.spec.ts。實際服務仍待授權。

## 2026-12-20 · 1.0.0-rc.1 本機候選版

- 在 main 的 b33692a 上增量開發，尚未部署。S9–11 新增 GitHub、CI、版本 RTM。S12–13 新增變更影響、缺陷複測、SIT、UAT 及本機發版。S14–16 新增 CRM、Confluence 與會議。S17–20 新增 RAID、11 項唯讀工具、管理報表、11 個示範情境、合成評估和環境範本。
- 新增 backend/app/rc、frontend/src/rc 與 Alembic 904c4ee12b01（前版 78bd670f2a43）。已套用本機 Docker。既有 PostgreSQL 及兩個 volumes 保留。升級前備份在 DB 容器 /tmp/sf-pre-rc-b33692a.dump，非長期備援。隔離還原核對四張核心表，原列未缺漏。備份後有一筆既有需求狀態更新、一張新 Mock 工單和一筆核准，均已保留。
- 最終 SQLite 48、PostgreSQL 48、pgvector 子集 18、Vitest 12、Playwright 15 全數通過。Ruff、ESLint、TypeScript、正式建置、Alembic、三組 Compose 結構、cfn-lint 及本機健康檢查通過。離線 100 筆合成任務集合一致 90 筆，資訊缺漏 10/20。尚無外部模型及真人結果。
- 續作先查 git status 和 [變更清單](docs/V1_CHANGES.md)。啟動使用 docker compose up --build，從 http://localhost:5173/demo 開始。重跑依 [測試報告](docs/V1_TEST_REPORT.md)，使用新的隔離資料庫。狀態見 [檢核](docs/24_Implementation_Checklist.md)，架構和操作見 [指南](docs/V1_COMPLETE_GUIDE.md)。
- Live Verification Pending。待授權再按 [外部驗證](docs/V1_INTEGRATION_STATUS.md) 執行。仍需改善資訊缺漏、真實資料的權限映射及權杖管理、大量資料分頁、正式人工驗收、負載及資安審查。履歷可用範圍見 [作品集](docs/V1_PORTFOLIO_EVIDENCE.md)。

## 2026-12-20 · 私人工作區與 AWS 試點準備

- 已完成[工作區與任務](docs/25_Team_Workspace.md)、獨立示範入口、密碼登入、成員邀請、進度歷程及權限限制。本機既有 PostgreSQL 已備份、升級，資料卷保留。
- [回歸測試](docs/V1_TEST_REPORT.md)通過。單機部署包已在本機產生並驗證，詳見 [AWS 手冊](docs/26_AWS_Pilot.md)。未上傳本機資料庫或帳號。
- 本次已驗證 AWS 登入並唯讀盤點已啟用區域，未找到可沿用的 EC2 或 Lightsail 主機。已核對東京區方案，尚待明確授權才建立付費資源。公開服務、外部整合、實機還原與企業驗收尚未執行。

## 2026-12-21 · 無伺服器試點

- GitHub main 的 d4878db 已驗證推送，該次 GitHub Actions 通過。以下無伺服器異動另計。
- [AWS SAM 試點](docs/27_AWS_Serverless.md)沿用 Vue、FastAPI 與 PostgreSQL。已完成 Lambda 打包、SQS 分析工作、重複投遞保護、網頁狀態自動更新、獨立資料庫遷移和選用的工作日同步排程。網站與排程預設關閉。
- SQLite 和 PostgreSQL 16 各 57 項、Vitest 12 項、Playwright 原 16 項與新增 1 項通過。Ruff、ESLint、TypeScript、正式建置、Docker Compose、SAM 與 cfn-lint 檢查通過。
- 未建立 AWS 資源或啟用外部服務。下一階段需經授權實測雲端網路、IAM、Aurora 休眠與帳單，另規劃實際第三方服務的網路出口及 Webhook 入口。

## 2026-12-21 · TPM 重新定位

### Phase 1 盤點與基準

以 dc288a4 與尚未提交的工作總覽修改為基準，保留本機既有資料。檢查現有 29 條畫面路徑、權限及模組。先前回歸 60 項 pytest、15 項 Vitest 及 18 項 Chromium 案例通過，建置中有熱更新切換，最終需在固定檔案下重測。Docker 三服務運行中。使用者已指定東京區付費私用試點、既有 IP 限制及持久展示，禁止自行公開、推送或搬移本機資料。


### Phase 2 ｜ 導覽與日常工作
主選單調整為總覽、需求、專案。助手移到右側，設定與使用指南改放帳號選單。新增需求支援貼上原文並建議標題，清單以八個工作欄位呈現。四種解析度及鍵盤操作留待整體回歸。


### Phase 3 ｜ 需求與變更
新增比較原核准版、目前版、補充文字，以及方案和決策保存。只有選擇建立新版本才追加原文並回到草稿。規則分析皆須人員核對。初步 pytest 已驗證提案、權限、重新分析、核准與舊版失效。

### Phase 4 ｜ 專案追蹤
專案計畫、時程、工作前置關係採增量建表，依組織限制查詢，以版本鎖阻擋覆寫與循環。已通過後端日期範圍、隔離與未完成前置工作測試。待瀏覽器驗證清單與時程。

### Phase 5 ｜ 驗收
逐條記錄驗收人、版本、時間、證據與退回原因。開始填寫後未完成的清單會阻擋 UAT，SIT 與開發狀態仍獨立。SQLite 回歸 62 項通過，接續整合測試。


### Phase 6 ｜ 助手與週報
共用抽屜提供當頁查詢、風險、工作摘要與雙語週報。日期限定於過去或今日，期間活動和目前狀態分開標示。支援編輯、複製、文字下載與瀏覽器列印 PDF。前端基本流程與週報測試已通過。未授權付費模型呼叫。

### Phase 7 ｜ GitHub 與實際進度
限定同組織、管理中的儲存庫及人工確認的開發關聯。整合專案內的工單、PR、提交、CI、驗收狀態及來源。無關聯時顯示尚無已確認成果。Live 模式沿用既有唯讀介面，尚未取得本輪外部串接驗證授權。


### Phase 8 ｜ 2026-12-21 本機與 AWS 驗證

- 已完成 3 個主要選單、需求四區、可追溯變更決策、專案與工作前置設定、逐條驗收、右側助手與中英文週報。舊進階功能從帳號選單進入。新增示範案例與獨立副本。
- 後端 SQLite、PostgreSQL 16 分別通過同一套 63 項 pytest，2 個相依套件棄用警告。Vitest 15 項、Playwright 20 項通過。Ruff、ESLint、TypeScript、Production build、Alembic check、Compose 驗證通過。最後調整間距後重新建置、執行 20 項 E2E、116 次四尺寸頁面檢查及 AWS 核對。
- 舊版資料筆數未變，Compose 服務已啟動。網站部署至東京區，資料庫為全新私有 Aurora，備份保留一天。先前未部署的進度記錄為歷史狀態。最初兩次建立因免費帳戶條件回復，未載入舊資料。已清理當次建立並確認無物件的空桶。
- 雲端已實測背景任務、跨工作階段持久化、RBAC、跨租戶隔離、雙語週報及 PDF。以網站回傳檔案核對本機正式建置相同。未變更 AWS 方案，未推送 GitHub。
- 待驗證包括真人操作、實際換網路、成本與還原演練，以及授權後的第三方 Live 串接。詳見 [測試證據](docs/Portfolio_Evidence.md)、[展示腳本](docs/Three_Minute_Demo.md)、[維護文件](docs/27_AWS_Serverless.md)及[檔案清單](docs/TPM_Changes.md)。

### 2026-12-21 ｜ 擁有者登入與現場展示

- 更新東京區原堆疊。IP 限制保留，新增專屬 owner 登入與展示選單。可開啟完整工作區，也可選擇清除瀏覽器的私人登入並展示隔離範例。沒有公開訪客登入、資料遷移、付費 AI 呼叫或帳戶升級。
- 本次 pytest 通過 64 項，既有相依套件有 2 項棄用提示。Vitest 17 項及 Playwright 22 項通過。Ruff、ESLint、TypeScript、前端正式建置、Compose 設定與 Lambda ZIP 隔離測試通過。手機間距調整後另跑 2 項登入展示流程通過。
- AWS 網站實測錯誤密碼拒絕、正確登入、工作區開啟、開始展示、跨分頁鎖定、展示中拒絕工作區 API、週報語言切換、結束展示及登出。以 CloudFront 已發布的函數測試其他 IP 皆遭拒，未實際更換網路。Windows 取密碼工具驗證至 CheckOnly，未改寫使用者剪貼簿。操作方式見[私人展示說明](docs/27_AWS_Serverless.md#登入與現場展示)。

## 2026-12-21 · 企業工作區介面精簡

- 已完成三項導覽、工作總覽四指標、全站助手、需求四區、專案五分頁及帳號選單。新增五個隔離的虛構專案與本機預覽，保留舊書籤、RBAC、私人展示與原有整合。
- 本機 pytest 67、Vitest 19、Playwright 23 項通過。Ruff、ESLint、TypeScript、正式建置、預設與正式環境 Docker Compose 設定驗證通過。Chromium 三種尺寸共檢查 150 組畫面，57 張截圖完成檢查。
- [交付與操作](docs/Workday_UX.md) · [前後畫面](docs/screenshots/workday/index.html) · [日後更新 AWS](docs/27_AWS_Serverless.md#本機介面改版的更新程序)。未推送 GitHub 或異動 AWS、既有資料庫與 volumes。線上驗證、外部整合及首次使用者五秒辨識測試待執行。


## 2026-12-21 · 公開原始碼與私用站自動部署

儲存庫已公開，提交改採 GitHub 隱私信箱。自動部署限定 main，測試後以短期身分更新應用程式與前端，保留登入、IP、原始資料及既有站台。已驗證本機 Lambda ZIP、隔離 PostgreSQL 與五項部署流程單元測試。線上執行狀態見 [Actions](https://github.com/Katherine623/specflow-ai/actions/workflows/ci.yml)。[暫停與回復方式](docs/27_AWS_Serverless.md#github-自動更新私用站)。

## 2026-12-21 · 交期風險與發布準備

- 在 main 的 a187e2a 基礎上完成本機調整。維持三個主選單。延遲分析以同專案工作相依關係推算，保留承諾日期。資料不足時不估算。Alembic 新版為 `8ea13df409ce`。
- 統一總覽、品質頁與發布紀錄的後端檢查。使用正式核准、最新提交與 CI、測試與簽核證據、負責人和回復確認。Live 模式新增必要流程名稱設定 `GITHUB_REQUIRED_WORKFLOWS`。
- SQLite、PostgreSQL 各 93 項，Vitest 25 項，Playwright 24 項通過。Ruff check、本輪格式、ESLint、型別、正式建置、三組 Compose 設定與資料庫升級通過。全庫 Ruff 格式仍指出原有登入草稿 aws_entry.py、owner_password.py，未改動相關草稿。
- 已讀取 GitHub 公開 PR 及工作流程，在本機驗證版本與阻擋。OpenAI 付費呼叫、Jira 沙箱讀寫、GitHub App 認證與企業 UAT 待授權或實測。無推送或 AWS 更新。既有部署保護會阻止資料庫版本不一致的更新。
- [操作流程、截圖、測試及服務授權](docs/28_Delivery_Review.md)

## 2026-12-21 · 私人站單一信箱登入

- [前版已部署至東京私用站](https://github.com/Katherine623/specflow-ai/actions/runs/50796866724)，資料庫已核對至 `8ea13df409ce`。本輪不變更資料庫、公開預覽或工作區角色。
- 私人站可一次性將原帳號切換為指定信箱，保留網站密碼並撤銷舊登入。未登入時僅提供欄位類型。重設網站密碼會沿用指定信箱。
- 本機 pytest 98 項、Vitest 25 項、私人登入與展示 Playwright 4 項、部署測試 8 項通過。Ruff、ESLint、型別及建置通過。另測試未指定信箱、錯誤密碼、舊帳號、信箱別名、舊 Cookie 和重設密碼。沒有寄送郵件。

## 2026-12-21 · 多案協調、決策與交付證據

- [40 份職缺及產品比對](docs/29_TPM_Field_Review.md)。本機版本維持三個主選單。總覽與專案可核對同人跨案交期、待決策及來源異常。決策支援指定人選、期限、選項、理由、撤回及中英文週報。發布準備可做唯讀分批試算，沿用整案正式檢查。
- Alembic `0265dab31ff8` 新增專案決策。臨時 SQLite 及 PostgreSQL 均完成重複遷移與既有工作保留測試。AWS 維護工具改為只接受從 `8ea13df409ce` 到上述版本的遷移。未在 AWS 執行。日後需由管理員先按維護程序核對與升級，原部署防護仍會拒絕結構不一致的更新。
- SQLite、PostgreSQL 各 105 項 pytest，Vitest 26 項，Playwright 27 項，部署單元測試 8 項及隔離 Lambda ZIP 整合測試通過。Ruff、ESLint、型別、正式建置、三組 Compose 檢查通過。保留兩項既有 Python 套件棄用警告。修正多條驗收條件的計數錯誤及總覽顯示模擬工單代碼問題。
- Bedrock 需求分析已加強工具回應驗證。未呼叫付費模型、推送 GitHub、改動 AWS 或連到真實企業 Jira。正式外部服務、企業 UAT、實際工時與節省時間仍待驗證。

## 2026-12-21 · 工作區標示與工單演練

- 主畫面僅保留工作區名稱。帳號選單和設定說明虛構資料來源，建單與逾時對帳均明示操作範圍。未接通的外部服務維持「未連線」。模擬模式只使用本機規則與隔離工單，不需要 Jira 或 Bedrock 憑證。
- 需求、交付、時間軸改用可搜尋的雙語工單編號，保留底層識別碼、正式 Jira 編號與舊網址。調整本機隔離情境中的單筆虛構客戶名稱，已先備份。未修改私人資料、推送 GitHub 或部署 AWS。
- 本機 SQLite pytest 105 項通過，保留兩項套件棄用警告。Vitest 27 項、Playwright 27 項通過，調整逾時提示後另重跑對帳案例通過。Ruff、ESLint、TypeScript、正式建置與三組 Compose 設定驗證通過。瀏覽器檢查中英文各 29 個頁面，另確認手機版工單抽屜與直達連結。未測試正式外部服務。

## 2026-12-21 · 私人站 Bedrock 需求分析

- 東京區私人站已發布 `owner-nova-7472f389fa09`，以線上原套件為基礎，只更新 Http、Analysis、前端及獨立推論服務。未更新 GitHub、Sync、Jira、登入機制、資料庫或遷移。尚未上線的跨案決策模組仍留在本機。後續部署前應保留本次程式並核對資料庫版本。
- 兩次合成需求推論成功，第二次用相同分析角色和私有網路、隔離的驗證函式執行，回傳一項功能、五個驗收條件和一項風險，驗證後已移除暫時函式。當時採用的每日額度已於 2026-12-22 取消。實際網站入口及靜態檔已核對，未登入讀取個人資料回 401。未代替擁有者登入，也未在正式工作區新增需求。
- 本機 pytest 108 項通過，保留兩個套件棄用警告。基礎設施測試 8 + 2 項、Vitest 27 項、Playwright 27 項加上另跑的付費確認案例 1 項通過。Ruff、ESLint、TypeScript、本機與發布版建置通過。試跑不代表所有輸入都能通過結構及引文驗證。

## 2026-12-21 · TPM 逐頁易用性檢查

- [檢查結果、導入順序及畫面比較](docs/30_TPM_Usability_Review.md)。以兩組隔離資料在本機比較原版與提案，逐項走查 28 個導覽路徑與相關詳細檢視。提案僅供比較，未修改本次檢查前的產品原始碼，未更動 AWS 或 GitHub。
- 比較版調整待辦順序、個人計數、依權限搜尋、報表統計範圍與週報編輯提醒。四種畫面配置最終檢查無頁面橫向溢出。另跑 11 項前端單元測試及 2 項後端針對性測試。正式採用前須確認使用者操作結果與線上版本相容。

## 2026-12-22 · TPM 工作流程與資料一致性複查

- [逐頁結果、畫面與採用建議](docs/31_TPM_Workflow_Review.md)。獨立提案在本機 5688 埠提供，區分個人和團隊待辦、前置工作、開發完成與待驗收、提案和修訂。調整助手輸入位置、日期顯示、來源連結及發布清單。
- 產品基準 pytest 108、Vitest 27、Playwright 28 項通過。隔離提案最終分別為 109、27、28 項通過。另通過 Ruff、ESLint、型別檢查、建置與專案 Compose 設定驗證。每版比對 47 項 × 4 種配置，另驗證 15 個中英文問題。
- 本輪僅更新檢查文件、截圖及本機獨立提案。未套用到產品程式，未推送、部署或呼叫付費模型，亦未驗證正式企業整合。

## 2026-12-22 · 技術專案經理完整流程複查

- [逐項檢查及重現方式](docs/32_TPM_End_to_End_Review.md)。以 5688 版為基礎，於 5788 埠檢查失效連結、報表匯出範圍、週報編輯及驗收明細、會議專案篩選與唯讀權限。未修改正式程式、私人資料或外部環境。
- 每版各 28 個入口 × 8 組情境。檢查版 pytest 110、Vitest 27、Playwright 28 通過。最後補充週報明細後重跑全套 pytest、4 項相關瀏覽器案例、36 組查詢與 12 條操作情境。Ruff、ESLint、型別、建置與 Compose 設定驗證通過。另核對需求編號升降序、兩頁資料、退款搜尋與單案試算表。

## 2026-12-22 · 精簡日常工作畫面

- 已套用至本機前端原始碼與 [5788 預覽](http://127.0.0.1:5788/)。保留三個主入口，首頁撤下重複的風險清單與跨案協調，急件仍有直接操作。專案追蹤可展開風險、決策與交期，收合時保留逾期決策數。需求預設五欄，可還原八欄。助手按需顯示內容，首頁可直接產生週報。帳號下可依權限搜尋或展開全部工具。
- 本機產品 Vitest 27 項、Playwright 28 項、ESLint、TypeScript 及正式建置通過。未變更後端、登入流程、資料或外部服務，未推送或部署。先前檢查版的其他後端、報表、會議和登入改動仍留在獨立預覽。
- 預覽以虛構資料驗證 28 個路徑 × 8 組情境，未發現頁面水平溢出、HTTP 或頁面程式錯誤。12 條操作情境通過，另驗證提問切換、草稿取消、逾期提示及雙向排序。[畫面對照](docs/Workday_UX.md) 使用相同資料，390 像素寬的首頁由 2,703 縮至 1,759 像素高，實際高度隨資料而異。

## 2026-12-22 · TPM 日常工作驗證及修正

- [28 個入口與前後畫面](docs/33_TPM_Daily_Workflow_Audit.md)。本機產品程式及 [5788 預覽](http://127.0.0.1:5788/) 已同步。失效連結、報表、會議、任務、助手和週報修正已進入本機產品。驗收在第一屏顯示缺口。未改登入、租戶、簽核條件及資料表，未推送或更新雲端。
- 36 組助手查詢筆數不符由 23 降為 0。最終 224 次頁面檢查、34 個連結對應 18 個落點、12 條跨頁操作通過。兩種資料庫環境各跑 pytest 111 項通過，另驗證會議與助手的 PostgreSQL 案例。Vitest 27、Playwright 29、提示調整後補跑 2 項通過。Ruff、ESLint、型別、建置、Compose 設定通過。

## 2026-12-22 · 東京私人站的 Bedrock 工作助手

- 在既有私人站部署，保留擁有者信箱、密碼、網路限制與原資料。後端 ZIP 的 SHA-256 前 12 碼為 `ba7900e13153`，首頁為 `c13a8b737c86`。已核對 Http、Analysis、Sync、Migrate、靜態檔與 CloudFront 更新。未推送 GitHub。後續發布前須將本機異動納入對應版本，舊 main 與線上遷移版本已不同。
- 原有需求分析、澄清後重新分析繼續使用 Nova Lite。助手問答、今日優先順序、專案風險、延期、提案與版本影響、追問信、測試案例及雙語週報新增逐次確認的推論操作。保留本機查詢、未確認時的規則摘要、人工採用及核准流程。展示頁與一般開發環境不發送付費請求，Jira 仍為模擬來源。
- 已移除 SSM 每日計數及對應權限。確認一次才入列一次，模型請求不自動重試，沒有應用程式每日次數上限。費用隨用量增加，保留單次輸入、輸出、逾時及短時間流量保護。模型角色僅可使用指定東京區模型。既有歷史計數保持原狀。
- 核對原始函式與近期還原點，分別備份原版。Aurora 由 `8ea13df409ce` 經 `0265dab31ff8` 升至 `9c21ae7d47a6`，新增專案決策與私人 AI 工作資料表。已檢查結構一致、無待套用異動。未重新初始化帳號或資料。
- 用虛構文字直接呼叫東京推論 Lambda 共 11 次，11 次通過結構驗證。包含 2 次助理提問、今日建議、風險、延期、雙語週報、變更、測試、追問、分析及重新分析。模型回報輸入合計 9,214 tokens、輸出 2,150 tokens。第 11 次英文提問成功。這是付費試跑紀錄，無法據此保證所有輸入的語意品質。
- 本機 SQLite 與隔離 PostgreSQL 各通過 114 項 pytest，基礎設施 10 項、Vitest 29 項、Playwright 30 項通過。Ruff、ESLint、TypeScript、正式建置、Docker Compose 設定通過。保留 Starlette 與 Mangum 的兩則套件棄用警告。瀏覽器的付費確認流程使用攔截回應。
- 線上桌機 1440 及手機 390 寬度核對首頁、私人信箱登入頁及資產。未登入讀取個人資料回 401。未代替擁有者登入、未送出私人工作區紀錄，未實測登入後由正式網站一路經 SQS 到模型。付費操作請選「進入工作區」。「開始展示」維持隔離。

## 2026-12-22 · TPM 工作流程複查與會議待辦追蹤（本機）

- 保留三個主選單。修正同一需求多個任務的到期日、負責人、標題與網址錯配。到期決策納入今日建議及模型預覽，問答可直接開啟來源。個人參與的需求及指派給自己的未完成任務提供不同入口。
- 會議建立者可在權限允許時確認建立團隊任務或連到現有任務。私人文件保留對照，看板不附逐字稿。沿用現有資料庫，無新增 migration。
- 修改前與完成版各 224 次入口載入，完成版另核對 36 項查詢、12 項跨頁操作、11 種失效需求連結與寬表格。詳見[逐頁結果、操作流程及畫面](docs/34_TPM_Workflow_Check.md)。
- 本機 SQLite 與隔離 PostgreSQL 16 各通過 116 項 pytest，基礎設施模擬測試 10 項，Vitest 30 項，Playwright 32 項。TypeScript、正式建置、ESLint、Ruff check、Docker Compose 設定通過。Starlette 與 Mangum 各有一則棄用警告。
- 本輪 7 個 Python 檔案符合 Ruff 格式。全庫額外執行格式檢查時，既有的 `backend/app/nova.py`、`backend/app/rc/risk.py`、`infra/deploy.py`、`infra/portfolio_snapshot.py`、`infra/test_deploy.py` 仍有排版差異，保留原狀。
- 本次在 [127.0.0.1:5945](http://127.0.0.1:5945/) 啟動獨立預覽，使用虛構資料。本機預覽服務結束後此網址會停用。既有工作區、GitHub、AWS、真實第三方服務均未異動。待真人五秒理解度與實際裝置驗證。

## Jira Cloud 本機 OAuth 2.0 與同步修正

- 新增 Windows 本機授權程式、DPAPI 密鑰檔與到期前自動換發，保留既有 Mock 和 API Token。程式驗證綁定的組織、站台、帳號及專案，禁止跨專案讀寫，建單不因 401 自動重送。另修正 Jira 多語系工單類型和 GitHub 儲存庫網址末尾斜線。
- 隔離工作區已用虛構資料實測兩次 Jira 換發、背景讀取及對帳。此分支將固定的環境改成可設定值，另以測試替身驗證回呼及換發，未對正式站台建單。Windows 本機後端 pytest 135 項通過，另有兩則相依套件棄用警告。Ruff 檢查與格式檢查通過。
- [設定及限制](docs/35_Jira_OAuth.md)。未啟用 AWS OAuth，也未將隔離工作區密鑰隨程式發行。

## 本機模型與私人庫驗證

- 隔離開發環境可明確設定 AI_MODE=ollama。使用本機 Llama 3.2，沿用既有結構化分析驗證和審核流程，未增加頁面。只在開發環境且已限制組織時可選。模型遺失、輸出截斷或內容格式不符會保留原稿並回報失敗，沒有規則式替補。
- 實測用虛構的部門報表排序需求。第一次模型輸出未通過資料驗證，修正欄位限制後取得完整分析。後端紀錄為輸入 385、輸出 533 個 token。審查時將排序、拒絕重複編號和權限限制具體化，保留原模型版本。
- 指定 Jira 測試專案的帳號、工單、權限及中繼資料核對成功。獨立私人庫的分支測試透過一次性自架執行器通過 16 項。GitHub App 成功同步同一 SHA 的工作流程與工作結果。這是核准前的獨立預跑，未作為已完成 PR、SIT 或 UAT 的依據。缺少交付證據時，發布 API 回 409。
- 本機 pytest 140 項、Vitest 30 項通過。Ruff、ESLint、型別檢查與前端建置通過。實際需求核准、建單、正式 PR 與該版本的 SIT、UAT 及交付判斷以後續各階段證據為準。沒有更新正式 AWS 或兩個儲存庫的 main。
