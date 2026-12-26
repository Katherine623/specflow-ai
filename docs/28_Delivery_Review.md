# 交期風險與發布準備

> 歷史紀錄 · 2026-12-21 · 交期風險檢查版。下文的版本、測試與連線狀態以當時環境為準。現況見[作品實測證據](Portfolio_Evidence.md)。

2026-12-21 · 本機驗證紀錄。截圖中的組織、客戶、工作、人名與建單結果均為隔離範例。日期以本次檢查日為基準。

後續已在東京私用站將資料庫升級到 `8ea13df409ce`。下方的未部署說明僅記錄先前本機階段。[雲端更新紀錄](../DEVELOPMENT_STATUS.md)及[網站維護程序](27_AWS_Serverless.md)另列，線上不載入本機測試庫。

## 三分鐘處理一個交期問題

本次預覽使用區域報表權限升級（`http://127.0.0.1:5288/projects?project=區域報表權限升級`），只在啟動本機預覽的電腦上可用。這是獨立工作區，和日常使用的資料庫分開。

| 時間 | TPM 操作 | 應看到或決定的事 |
|---|---|---|
| 0–30 秒 | 在「專案追蹤」開啟「區域報表權限升級」 | Marcus Lee 的後端權限 API 等待資安確認。工作逾期 1 天，整個專案可能延遲 3 天。 |
| 30–75 秒 | 點「查看受影響工作」 | 先確認資安範圍，再與前端、測試和營運主管協調。前端整合 2 天、權限測試 2 天、驗收 1 天，從 12/23 起算，最晚到 12/28。 |
| 75–120 秒 | 在本機範例按「更新預計完成日」，將 API 預估由 12/23 改成 12/22 後儲存 | 預估交付改成 12/27，延遲縮為 2 天，原訂 12/25 保留。更新預估不會解除阻礙。有實際進展後才更新工作狀態。 |
| 120–155 秒 | 切換「發布準備」，點第一個「處理此項」 | 查看受阻工作，核對原因與負責人。正式使用時由 PM 或被指派的工程師依事實更新狀態。 |
| 155–180 秒 | 回專案，開啟「AI 助手」，詢問「交期可能延遲多久？」或產生中英文週報 | 核對規則摘要與工作狀態，自行決定要如何與客戶協調。系統不會代為通知。 |

若工作區沒有這個案例，在既有專案按「編輯計畫」設定交付日。進入「工作」新增或挑選工作，用「前置工作」指定依賴關係。已有截止日、負責人或計畫的工作可直接使用。使用預估欄位前，請先把資料庫升級到 `8ea13df409ce`。

## 怎麼看交付風險

「總覽」與「風險與決策」共用同一張卡片。系統會找出尚未完成的逾期、受阻、預估超出原始排程或前置順序有衝突的工作，並檢查未結案的計畫與逾期里程碑。沒有交期風險時不顯示卡片。上方為主要原因，展開後列出各項工作、負責人、前置工作及日期。每項工作只列一次，平行分支分別標示其前置工作。

- 「預計完成日」是負責人提供的預估。「剩餘工期」是仍需投入的日曆天數，0 表示可以當天完成，空白表示未知。PM 或管理員可更新預估，其他角色保留原本權限。儲存沿用修訂號和歷程紀錄。
- 起算點取今天和未完成前置工作的最晚完成日。如果同時填了預計完成日和剩餘工期，取較晚的可行日期。未受波及且排程仍可行時，可沿用既定截止日。工期不會自動倒數，請依實際進度更新。
- 專案預估取原承諾日與各未完成工作預估的最大值。只計超過承諾日的天數，平行路徑不加總。舉例來說，兩組工作各於 12/26、12/28 完成，交期是 12/25，結果為延遲 3 天。若交期是 12/29，則由緩衝吸收。
- 尚未解除阻礙又無可信日期、欠缺專案交期、受影響的後續工期不明、仍有無法排程的工作、循環相依或逾期里程碑無法對應工作時，顯示「待確認交期」。既有里程碑沒有工作關聯，系統不會自行猜測。已完成工作不再傳播延遲。
- 一般情況採規則建議，最多三項。經管理員啟用且使用者逐次同意後，OpenAI 可以從後端給定的建議中挑出優先項目。此操作只傳固定風險類別，不傳名稱、日期、工單內容或備註。模型無權設定日期、寫入排程、變更狀態或發送訊息。若模型失敗，保留原規則建議。

## 現在能否上線

在「發布準備」先看紅色的阻擋原因，其次處理黃色的待確認項目。綠色代表目前專案證據符合政策。每個缺口優先顯示一個可處理的來源，修正後重新整理即可看到其餘缺口。檢查涵蓋同一組織、同一專案內所有目前版本與工作。沒有需求時只提示先關聯需求，不允許空專案放行。

| 檢查 | 判斷與處理 |
|---|---|
| 正式核准 | 核對目前需求版本的最後一筆人工核准紀錄及需求狀態，草稿或歷史版本不能代替。 |
| 開發完成 | 關聯的 Jira 工單已同步且完成，所有專案工作和需求工作均完成。沒有另外拆工作時仍需 Jira 證據。 |
| 最新 CI | 人工確認受管理儲存庫的 PR 與目前 head SHA，或確認明確的 commit。每個儲存庫、SHA、工作流程依執行識別碼與重跑次數取最新結果。完成、結論成功且可見的工作均成功才通過。 |
| 測試案例 | 所有驗收條件必須連結已確認的案例，各案例最新執行對應當前提交且通過。失敗的測試報告也會阻擋。 |
| SIT、UAT | 兩關各自簽核，先 SIT 再 UAT。證據異動後重新核對，逐條驗收一旦啟用即須完成。 |
| 缺陷 | 尚未關閉的相關缺陷都阻擋。複測並完成關閉才解除。 |
| 變更重驗 | 修改需求後，即使再跑 AI 分析，仍以新版本的核准、測試、開發證據與簽核判斷。沒有修改時仍檢查其餘條件。 |
| 負責人與回復方案 | 「編輯計畫」指派具工作權限的負責人。確認實際回復方案後再勾選。系統保存確認狀態，不會自行執行回復。 |

正式 GitHub 儲存庫需設定必要工作流程名稱。同步快照超過 24 小時、同步失敗、找不到最新 PR、工作仍執行或結果不明均無法放行。案例及 CI 時效沿用 `TEST_TTL_DAYS`，預設 30 天。正式模式目前保守檢查同一 SHA 讀到的全部工作流程，跳過的工作、分頁不完整或缺少必要流程也不能證明通過。同步範圍為最後更新的 12 筆 PR 與最近 12 次執行，較舊證據不在範圍時需重新核對，不能引用另一個 SHA。直接指定提交時以人工選定的完整 SHA 為準，若改版請重新關聯。

記錄發布仍需 PM 或管理員指定目前版本並確認，伺服器會再次檢查整個專案。這個動作只新增發布紀錄，不會部署 AWS、關閉 Jira 或代替客戶簽核。

## 畫面

[桌機摘要](screenshots/delivery/overview.png) · [展開關聯工作](screenshots/delivery/impact-1440.png) · [平板](screenshots/delivery/impact-768.png) · [手機](screenshots/delivery/impact-390.png) · [英文深色](screenshots/delivery/dark.png)

[目前不可發布](screenshots/delivery/blocked.png) · [等待確認回復方案](screenshots/delivery/pending.png) · [可以發布](screenshots/delivery/ready.png)

![專案總覽與交付風險](screenshots/delivery/overview.png)

## 整合驗證與待授權項目

本機採 Mock。正式測試應使用隔離沙箱，關閉 `DEMO_LOGIN`，將 `LIVE_ORG` 設為已授權的組織代碼，使用該組織的非範例帳號。金鑰由後端環境或支援的密鑰檔提供，不要貼到聊天、前端、日誌、截圖或 Git。啟用服務前確認沙箱與權限，避免從範例環境直接切換既有資料。

### OpenAI

- **已驗證** 本機測試涵蓋原文、結構化分析、釐清、驗收條件、人工修改及核准。另以替身核對 Responses 解析、兩份輸入的不同問題和驗收條件、缺少結構化輸出的拒絕行為。合成樣本評估只反映本機規則。
- **仍需提供** 從 [OpenAI 專案金鑰頁](https://platform.openai.com/api-keys) 建立後端金鑰。設定 `AI_MODE=openai`、`OPENAI_MODEL`、`OPENAI_API_KEY`。請另外授權付費用量、可用模型及可送出的資料範圍。參考[官方金鑰說明](https://help.openai.com/en/articles/4936850-where-do-i-find-my-openai-api-key)。
- **實測步驟** 分別輸入「代理主管僅可下載自己部門報表，七天後失效」和「退款超過五千元須雙人覆核，操作留下紀錄」。確認服務與模型名稱，核對兩案在角色、例外、待確認問題和驗收條件上的差異，回覆問題並重新分析。人工修改後檢查原始輸出仍可回查，再由 PM 核准。不得根據結果直接建單。若要驗證交期建議排序，另開 `COPILOT_MODEL_ENABLED=true` 並在卡片上逐次同意，核對日期與排程在操作前後一致。

### Jira Cloud

- **已驗證** 本機 Preview、人工確認、建單、儲存 Issue Key、同步至 Done 和專案進度。重送、逾時、未知結果與對帳均有回歸測試。`python -m app.jira_probe` 完成本機 11 個欄位檢查。
- **仍需提供** 向 Jira 管理員申請獨立沙箱、可瀏覽專案與測試工單的帳號、工單 Key。依 [Atlassian API Token 說明](https://support.atlassian.com/atlassian-account/docs/manage-api-tokens-for-your-atlassian-account/) 建立符合公司規範的 Token。設定 `JIRA_MODE=live`、`JIRA_READ_ENABLED=true`、`JIRA_BASE_URL=https://你的站名.atlassian.net`、`JIRA_EMAIL`、`JIRA_API_TOKEN`、`JIRA_PROJECT_KEY`。現有用戶端使用站台網址及 Basic Auth，若組織只允許其他閘道，需另行確認相容性。
- **實測步驟** 在 backend 以 `python -m app.jira_probe --live --key TEAM-123` 讀取已授權的既有沙箱工單，代換範例 Key。核對身分、專案、瀏覽權限與欄位。另取得[建立議題權限](https://developer.atlassian.com/cloud/jira/platform/rest/v3/api-group-issues/)及明確寫入授權，才可進行一次人工核准、預覽與確認。核對遠端只有一筆、Key 留存，重送被拒絕。結果未知時先對帳。由授權人員更動測試狀態，再由本系統讀取，核對進度與驗收獨立。

### GitHub 與 GitHub Actions

- **已驗證** [SpecFlow AI](https://github.com/Katherine623/specflow-ai) 查無 PR，且原設計將本儲存庫歸為內部。讀取 [main 實際執行](https://github.com/Katherine623/specflow-ai/actions/runs/50765305713) 時，測試工作成功，部署工作因資料庫遷移保護中止。兩者用途與受管理專案的發布證據分開。
- **公開資料部分驗證** 在全新本機資料庫建立合成需求，使用 GitHub CLI 作唯讀 HTTP 傳輸，經既有 GitHub 資料解析、手動關聯、確認、追溯和發布判斷。共 28 次 GET，限制抓取 3 筆 PR 和 5 次工作流程執行。[actions/checkout PR #2630](https://github.com/actions/checkout/pull/2630) 對應 `cd65d193f36ec87919b80a2db727372d637f2955`。同一 SHA 取得的四次執行均為 `action_required`，包括 [Build and Test](https://github.com/actions/checkout/actions/runs/50372510579)。系統阻擋發布，另一個 SHA 的成功紀錄沒有被採用。未在外部專案新增任何關聯。此操作無法證明正式 GitHub App 認證、私庫存取或成功放行。
- **仍需提供** 指定一個獲准的受管理沙箱儲存庫，提供有既有 PR、成功與待處理紀錄的測試範圍及必要的工作流程名稱。安裝限該庫的 GitHub App，授予 Metadata、Contents、Pull requests、Actions 唯讀權限。依[官方安裝權杖說明](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/generating-an-installation-access-token-for-a-github-app) 在後端輪替短期權杖。設定 `GITHUB_READ_ENABLED=true`、`GITHUB_REPOSITORIES=owner/repository`、`GITHUB_INSTALLATION_TOKEN_FILE` 或 `GITHUB_INSTALLATION_TOKEN`，並以 `GITHUB_REQUIRED_WORKFLOWS` 指定逗號分隔、大小寫相符的工作流程名稱。目前正式環境共用這份必要清單。
- **實測步驟** 由 Admin 以 Live 模式加入允許的儲存庫。在專案交付頁確認 PR 對應的需求或 Jira 工單，與 [Actions API](https://docs.github.com/en/rest/actions/workflow-runs) 比對完整 SHA、執行識別碼、重跑次數和結論。驗證新版未測、失敗、同步異常、全部完成四種情況。優先選用現有資料，不觸發遠端重跑或寫入。模擬測試已涵蓋成功、失敗、新版替換及跨組織拒絕。

## 本機驗證與交付範圍

| 項目 | 本機結果 |
|---|---|
| 改版前基準 | pytest 68、Vitest 24、Playwright 23 通過 |
| 後端 | SQLite 與 PostgreSQL 16 各 93 項通過，為同一組測試。兩項相依套件棄用警告來自 Starlette 測試用戶端及 Mangum 事件迴圈。 |
| 前端 | Vitest 25 項、Playwright Chromium 24 項通過。桌機 1440、平板 768、手機 390 像素，含雙語與明暗介面檢查。 |
| 靜態檢查與建置 | Ruff check、此次異動的 Python 格式、ESLint、vue-tsc、正式建置通過。全庫 Ruff 格式另有原本登入草稿的兩處檔案未通過，保留現況。 |
| 資料庫與設定 | SQLite、PostgreSQL 由前版加入既有任務後升級兩次，檢查保留的交期、修訂號、新欄位空值與 Alembic check。另驗證全新 PostgreSQL、預設／測試／正式 Compose 設定。 |
| 額外離線驗證 | 需求分析 30 個案例、跨功能評估 100 個合成樣本已執行。沒有付費呼叫或正式人工評分。 |

完整瀏覽器案例使用本機測試帳號及模擬服務，包含需求分析、人工核准、確認建單、指派與相依、受阻、更新預估、開發完成、失敗 CI、修正版、缺陷複測、SIT、UAT、確認回復方案、記錄發布及週報。測試中的簽核不代表企業已完成正式驗收。

本次未推送、未修改 AWS、未修改既有資料庫或 Docker volumes。既有自動部署對資料庫版本差異採保護性中止，本版含新遷移。後續部署需另行確認遠端版本、備份及維護時段，按[伺服器部署程序](27_AWS_Serverless.md)處理升級並驗證登入與資料，再部署相符的程式碼。不可只推送後就假定網站已更新。

## 本次修改檔案

共 44 個檔案，含 8 張截圖。既有登入草稿 `backend/app/aws_entry.py`、`backend/app/owner_gate.py`、`backend/app/owner_password.py`、`frontend/src/OwnerLogin.vue` 與 `frontend/e2e/owner.spec.ts` 不列入這次交付。

### 後端

- `backend/app/rc/briefing.py`
- `backend/app/rc/copilot.py`
- `backend/app/rc/delay.py`
- `backend/app/rc/models.py`
- `backend/app/rc/providers.py`
- `backend/app/rc/quality.py`
- `backend/app/rc/readiness.py`
- `backend/app/rc/trace.py`
- `backend/app/rc/work.py`
- `backend/migrations/versions/8ea13df409ce_task_forecast.py`

### 前端

- `frontend/src/focus/DelayImpact.vue`
- `frontend/src/focus/ProjectPanel.vue`
- `frontend/src/focus/brief.test.ts`
- `frontend/src/focus/brief.ts`
- `frontend/src/rc/Quality.vue`
- `frontend/src/rc/Trace.vue`
- `frontend/src/rc/shared.ts`

### 測試

- `backend/tests/test_analysis_contract.py`
- `backend/tests/test_delay.py`
- `backend/tests/test_rc.py`
- `backend/tests/test_release_gate.py`
- `frontend/e2e/delivery-impact.spec.ts`
- `frontend/e2e/delivery.ts`
- `frontend/e2e/rc.spec.ts`
- `frontend/e2e/tpm.spec.ts`

### 設定及文件

- `.env.example`
- `DEVELOPMENT_STATUS.md`
- `README.md`
- `docs/06_Database_ERD.md`
- `docs/07_API_Specification.md`
- `docs/11_SIT_Test_Plan.md`
- `docs/12_UAT_Test_Plan.md`
- `docs/13_Requirements_Traceability_Matrix.md`
- `docs/17_User_Manual.md`
- `docs/28_Delivery_Review.md`
- `docs/V1_INTEGRATION_STATUS.md`

### 瀏覽器截圖

- `docs/screenshots/delivery/blocked.png`
- `docs/screenshots/delivery/dark.png`
- `docs/screenshots/delivery/impact-1440.png`
- `docs/screenshots/delivery/impact-390.png`
- `docs/screenshots/delivery/impact-768.png`
- `docs/screenshots/delivery/overview.png`
- `docs/screenshots/delivery/pending.png`
- `docs/screenshots/delivery/ready.png`
