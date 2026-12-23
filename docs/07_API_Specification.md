# REST API
[Swagger](http://localhost:8000/docs) 與 [OpenAPI JSON](http://localhost:8000/openapi.json) 由 FastAPI 產生。下表省略 /api。以 application/json 傳輸，除 health、accounts、demo-login 及使用獨立簽章的 jira/webhook 和 github/webhook 外皆需 Authorization Bearer。ID 使用 UUID，REQ-xxxx 是顯示編號。業務時戳為 UTC。
|方法與路徑|角色與輸入|結果|
|---|---|---|
|GET /health|公開|資料庫連線|
|GET /accounts、POST /demo-login|開發模式，以 id 選擇模擬會員|短期 token|
|GET /me、POST /logout|已登入|角色與模式、終止 Demo 工作階段|
|GET /members、POST /members|Admin 提供 name、email、role|成員清單或一次顯示的登入 token|
|PATCH /members/{mid}、PATCH /organization|Admin 設置 role 或 name、jira_enabled|更新結果|
|GET /dashboard、GET /examples|已登入|KPI、圖表或五案例|
|GET /requirements|q、status、priority、sort、desc、page、size 1–100|total、items|
|POST /requirements|PM/Admin，title、customer、project、source、original，delivery 可空|201 與草稿詳情|
|GET /requirements/{rid}|所屬企業|input、result、ai、history、events、issue、feedback|
|PUT /requirements/{rid}|PM/Admin，完整原文欄位和 revision|回 Draft 並保留舊版本|
|GET …/{rid}/versions/{number}|已登入|指定快照、AI 與 Jira|
|POST …/{rid}/feedback|Engineer/PM/Admin，content|更新後詳情|
|POST …/{rid}/analyze|PM/Admin，revision、answers 以問題代碼為鍵，開發可 simulate_failure|詳情含 error 或結果|
|POST …/{rid}/recover|PM/Admin，revision|五分鐘後可解除中斷的分析|
|PATCH …/{rid}/review|PM/Admin，revision、完整 result|存人工快照|
|POST …/{rid}/decision?approve=true 或 false|PM/Admin，revision|核准或退回|
|GET /jira/test|PM/Admin，可帶 issue_type，預設 Task|連線、專案、類型、欄位與權限|
|GET …/{rid}/preview|PM/Admin|專案、描述、標籤及追蹤碼|
|POST …/{rid}/jira|PM/Admin，revision、confirm 必須為 true、scenario|只處理 Approved 或 Jira Failed|
|POST …/{rid}/reconcile|PM/Admin，revision、verified_absent 預設 false|對帳且不建單|
## 呼叫順序
建立需求後保留回傳的 id、revision。修改需求與建單使用最近回應的 revision，與歷史版本 number 分開。先 POST analyze，再根據 questions 回傳的 id 提交 answers，例如 {"revision":3,"answers":{"Q-1":"限本部門主管匯出 CSV"}}。核准與建單分別呼叫。舊 revision 回 409，重新讀取後核對差異。401 重新登入，403 權限不足，404 租戶內不存在，422 驗證失敗，502 上游查詢不可用。分析與建單業務失敗可返回 200，必須檢查 status 和 error。
## 外部契約
OpenAI [Responses 快速入門](https://developers.openai.com/api/docs/quickstart) 與 [Structured Outputs](https://developers.openai.com/api/docs/guides/structured-outputs) 對應 app/ai.py 的 responses.parse、text_format、store=False。API 金鑰在後端。提示詞位置 app/prompts/v1.txt。
Jira 採 [Cloud Basic Auth](https://developer.atlassian.com/cloud/jira/platform/basic-auth-for-rest-apis/) 的站點電子郵件與 API Token，僅供單一組織自行託管。[議題與建立欄位](https://developer.atlassian.com/cloud/jira/platform/rest/v3/api-group-issues/) 對應 v3 createmeta、ADF description、issue POST。依 [權限 API](https://developer.atlassian.com/cloud/jira/platform/rest/v3/api-group-permissions/) 檢查 BROWSE_PROJECTS、CREATE_ISSUES。[增強搜尋](https://developer.atlassian.com/cloud/jira/platform/rest/v3/api-group-issue-search/) 以 project 與 sf-版本 UUID 標籤在 search/jql 查回。搜尋可能有延遲，空集合需要人工核對。公開分發前評估 OAuth 3LO。

## 交付同步 API · 0.2.0

|方法與路徑，省略 /api|授權與參數|結果|
|---|---|---|
|GET /me|會員|新增 jira_read_enabled 標示 Live 讀取設定。組織另須開啟 jira_enabled|
|GET /requirements|會員，保留 q、status、priority、sort、desc、page、size|新增 delivery 快速篩選。每列為最近成功建單版本的交付資訊。未連結時 issue_id 為 null|
|GET /requirements/{rid}/delivery|會員，可選 issue_id 為該需求已連結的工單 UUID|items 由新版到舊版，current 為選中工單或 null。另有 version、enabled、scheduled、interval 秒數，以及 runs、webhooks、history|
|POST /requirements/{rid}/sync|PM 或 Admin，必填 issue_id，可選 reconcile 布林及 scenario 字串|回傳更新後的 delivery 結構，僅新增或修正本機追蹤資料，不需異動需求 revision|
|POST /jira/webhook|簽署的原始 JSON，最大 1 MiB，事件 jira:issue_updated|202 回傳 result，可能為 pending、processed、duplicate、stale 或 ignored|

### 清單與明細
- delivery 可選 all、unlinked、progress（含 blocked）、overdue、testing、done、error。q 增搜 Jira Key、摘要、工程負責人。sort 新增 jira_key、jira_status、assignee、due_date、overdue_days、risk、sync_state、last_synced_at。size 限 1–100。
- 快照包含 issue_id、jira_version、jira_mode、jira_key、jira_url、jira_summary、jira_status、jira_category、category_key、stage、assignee、jira_priority、due_date、jira_updated_at、resolution、overdue_days、risk。同步欄位為 sync_state、last_synced_at、next_sync_at、retry_after、failures、sync_error。UTC 時間字串未加時區尾碼，日期為 YYYY-MM-DD。
- runs 與 webhooks 各取該工單最新 50 筆，前者依 ordinal 降冪。history 合併同需求各版工單的狀態變更。活動時間軸另讀 GET /requirements/{rid} 的 events。
- 手動讀取範例為 `{"issue_id":"00000000-0000-0000-0000-000000000001","reconcile":true}`。實際請替換為該需求的 issue_id。reconcile 預設 false。設為 true 時重新讀取並記錄差異，與既有 /reconcile 的建單結果核對分開。
- scenario 僅限 Mock，可選 normal、delayed、blocked、testing、done、failure、duplicate、out_of_order、rate_limit、reopened。省略即讀取目前工單。失敗亦可能回 200，檢查 current.sync_state（pending、ok、failed、rate_limited）和 runs 的 outcome（updated、unchanged、stale、failed、rate_limited）。
- 無權操作或組織關閉回 403，跨組織、跨需求、錯誤工單回 404。Live 未允許回 409，格式不符或 Live 帶模擬情境回 422，冷卻期操作回 429。

### Webhook 與遠端契約
採 [Jira Cloud 管理員 Webhook 的秘密簽署方式](https://developer.atlassian.com/cloud/jira/platform/webhooks/)。以原始內容驗證 X-Hub-Signature 的 sha256= 十六進位 HMAC，採固定時間比對。部署未設密鑰或 Live 未就緒回 503，簽章錯誤 401，資料無效 400，超過大小 413。timestamp 為 Unix 毫秒，拒絕超前逾 5 分鐘。X-Atlassian-Webhook-Identifier 缺少時改用內容 SHA-256，並獨立檢查內容重送。未連結 Key 或其他事件類型直接忽略。簽章通過仍須符合既定組織與來源，Live 不直接信任通知內的工單狀態。

[Get issue](https://developer.atlassian.com/cloud/jira/platform/rest/v3/api-group-issues/#api-rest-api-3-issue-issueidorkey-get) 限讀取 project、summary、status、assignee、priority、duedate、updated、resolution。頂層 key、status.statusCategory 及已驗證的站點產生其餘欄位。僅取負責人顯示名。限流遵循 [Atlassian 的 Retry-After 說明](https://developer.atlassian.com/cloud/jira/platform/rate-limiting/)。參見[驗證程序](21_Jira_Delivery.md)。

## 1.0.0-rc.1 新增契約

依執行中的 OpenAPI 擷取，共 41 個方法與路徑組合。表內為完整路徑，本文型別可在 [Swagger](http://localhost:8000/docs) 展開查看。會員請用 Authorization Bearer。GitHub Webhook 改驗原始本文、X-Hub-Signature-256、事件名與 delivery ID。

|方法|路徑|JSON 型別|查詢參數|
|---|---|---|---|
|GET|/api/repos|||
|POST|/api/repos|app__rc__connectors__Create||
|POST|/api/repos/{repo_id}/sync|Sync||
|PATCH|/api/repos/{repo_id}||enabled|
|POST|/api/links|Connect||
|PATCH|/api/links/{link_id}||state|
|POST|/api/github/webhook|||
|POST|/api/ci/reports|Import||
|GET|/api/ci||scope|
|GET|/api/trace||rid, vid, fmt|
|GET|/api/impact/{rid}||vid, previous|
|POST|/api/impact/verify|Verify||
|POST|/api/knowledge|Upload||
|GET|/api/knowledge||q, kind, doc|
|POST|/api/knowledge/{did}/revoke|||
|GET|/api/quality/{rid}||vid|
|POST|/api/quality/plans|Draft||
|POST|/api/quality/confirm|Confirm||
|POST|/api/quality/run|Run||
|POST|/api/quality/defects/{did}/retest|Target||
|POST|/api/quality/sign|Sign||
|POST|/api/quality/release|Publish||
|GET|/api/integrations|||
|GET|/api/crm|||
|POST|/api/crm/sync||mode, full|
|POST|/api/crm/{sid}/draft||confirm|
|POST|/api/knowledge/confluence|Page||
|GET|/api/audit|||
|GET|/api/meetings|||
|POST|/api/meetings|Meeting||
|PATCH|/api/meetings/{did}/actions/{n}||status|
|POST|/api/meetings/{did}/draft||confirm|
|PUT|/api/risks/limits|Limits||
|POST|/api/risks|Entry|item|
|GET|/api/risks||en|
|POST|/api/copilot|Ask||
|GET|/api/reports||start, end, project, customer, owner, kind, en, fmt|
|GET|/api/workspace|||
|POST|/api/demo/{code}||copy_id|
|POST|/api/demo/{rid}/repository|||
|GET|/api/evaluation|||

- 讀取限組織會員，私人文件、會議另查擁有者與來源權限。audit、門檻、儲存庫啟停、Live 匯入限 Admin。PM 與 Admin 可編輯，Engineer 可建立案例提案、匯入測試報告、執行及要求複測。Demo 限開發模式會員。Copilot 只讀業務資料，另寫稽核。
- 版本型操作傳 requirement_id 與 version_id，寫入須為最新版本。範例 `GET /api/trace?fmt=csv`、`GET /api/reports?kind=weekly&en=true&fmt=json`、`POST /api/copilot` 本文 `{"question":"哪些 Jira 完成但未驗收？","tool":"get_uat_status"}`。工具回傳 conclusion、sources、updated、action、missing 和 total。
- 成功一般為 200，事件受理為 202。401 驗證失敗，403 權限不足，404 無可見記錄，409 版本衝突或證據不足，413 過大，422 欄位不符，429 限流，502 來源錯誤。GitHub 同步以 ok 和歷史紀錄表示上游失敗，避免把 HTTP 200 視作成功。
- RTM 的 metrics 含 numerator、denominator、value。報表 JSON 回傳 indicators、coverage、statuses、trend、risk、items、generated、demo。Excel 使用 fmt=xlsx。Power BI 可用受控服務身分讀取，尚未取得專用 BI 憑證或測試連線。

## 工作區與任務

|方法與路徑|用途與限制|
|---|---|
|GET /api/access|回傳 signup、auto_demo，前端據以顯示入口。|
|POST /api/access/create|僅限開發環境開放註冊時傳入 organization、name、email、password，建立空組織及管理員。|
|POST /api/access/activate|受邀成員傳入 email、invitation、password。啟用後作廢邀請碼。|
|POST /api/access/sign-in|email、password 換取 12 小時工作階段。密碼長度 12 至 128。|
|GET /api/tasks|成員讀取本組織任務與進度。|
|POST /api/tasks|PM、Admin 傳入 title、assignee_id，可附 detail、requirement_id、due、priority。|
|PATCH /api/tasks/{tid}|必帶 revision。支援 todo、doing、blocked、done。進入 blocked 時必填 comment。Engineer 僅能更新自己受派的狀態與留言。舊版本回 409。|
|GET /api/tasks/{tid}/history|讀取變更、留言、作者與版本。跨組織查詢回 404。|

操作步驟見[工作區教學](25_Team_Workspace.md)。

## 非同步分析

POST /api/requirements/{rid}/analyze 仍要求 PM 或 Admin 與當前 revision。原有同步模式回 200。設定 ANALYSIS_QUEUE_URL 後回 202 和 Analyzing 的需求快照。前端每五秒 GET /api/requirements/{rid} 直到完成，沒有額外開放工作查詢或遷移端點。佇列無法接受工作回 503，請先重新讀取需求。已領取的工作如遇程序中斷，確認狀態後五分鐘可用既有 recover 端點。開發時設定 LOCAL_ASYNC_ANALYSIS=true 可用本機背景工作測試，不會連線 AWS。


## TPM 工作介面

所有路徑以 `/api` 開頭，須有有效會員權杖。「編輯」限 PM 或 Admin。未登入回 401、角色不足回 403、跨組織資源回 404、版本衝突或相依阻擋回 409、輸入錯誤回 422。

| 方法與路徑 | 權限 | 契約 |
|---|---|---|
| GET /briefing | 會員 | 日期、更新時間、專案健康、去重待辦、開發分子分母、負責人、來源連結 |
| GET /briefing/weekly | 會員 | project、start、end 可選，日界採工作區設定，預設近七天，回 zh、en、from、to、has_data |
| GET /requirements | 會員 | brief=true 加入摘要資料。保留關鍵字、排序、分頁與交付篩選 |
| GET /changes/{rid} | 會員 | 決策版本、決策人、提案、理由和證據 |
| POST /changes/{rid} | 會員 | revision、proposal。預覽原核准版、現版、補充內容、相關任務與檢查 |
| POST /changes/{rid}/decision | 編輯 | 另帶 option 為 phase、scope 或 plan，reason 必填。apply 預設 false，為真才追加原文並重設審核 |
| POST /plans | 編輯 | name、owner_id、start、due、status、milestones。更新須附 project_id、revision。里程碑有 title、due、done |
| GET 或 POST /tasks | 讀取為會員，建立限編輯 | 支援 project_id。GET 回傳 members、tasks、requires |
| PUT /tasks/{tid}/dependencies | 編輯 | revision、requires 取代前置清單，拒絕循環、跨專案及非法完成 |
| GET /checklist/{rid} | 會員 | 目前版本、逐條狀態、歷史、開發、CI、SIT、UAT 和交付 |
| POST /checklist/{rid} | 編輯 | version_id、code、ordinal、state、comment、evidence、reason。pending、passed、failed、retest 四態。通過要證據、未通過要原因 |
| POST /showcase | 示範編輯 | 同組織重複載入傳回同一案例，指定新的 copy_id 才另建 |
| POST /copilot | 會員 | question、rid、project、en、tool、use_model。受控查詢，未授權不可呼叫外部模型 |

範例先從需求詳情讀取 revision，使用 POST /changes/{rid} 預覽。

```json
{"revision": 3, "proposal": "代理主管也能下載，但權限只有七天。"}
```

欲保存決策，加上 option、reason 與 apply，改送決策端點。每次收到 409 均需重讀版本，不要盲目重試。

## AWS 私人展示帳號

僅適用於 `DemoWorkspace=true` 的 AWS Lambda。先檢查 CloudFront 來源憑證及網站啟用狀態。這組 API 在 FastAPI 前處理，不改本機 API 契約。所有回應設為 no-store。

| 方法與路徑 | 用途 | 限制與結果 |
|---|---|---|
| GET /api/access | 判斷是否顯示擁有者登入頁 | 未登入回傳 owner_locked。已指定信箱時另提供 owner_login=email，不回傳信箱或摘要。登入後回傳 owner、expires_in、auto_demo、signup |
| POST /api/owner/unlock | 驗證唯一帳號與網站密碼 | 透過 HTTPS 送出 JSON 欄位 username、password。指定信箱後，舊帳號及舊式標頭登入均拒絕。驗證失敗一致回 403，成功設定一小時的 Secure、HttpOnly、SameSite=Strict Cookie |
| POST /api/owner/present | 載入三筆示範及雙語週報 | 需擁有者 Cookie，回應同時清除 Cookie，無查詢或寫入業務資料 |
| POST /api/owner/lock | 清除目前瀏覽器的擁有者 Cookie | 工作區登出先使用既有 /api/logout 撤銷應用程式的登入權杖 |

未登入的帳號清單、Demo 登入、展示資料及其他工作區請求均回 401。工作區 API 繼續套用原本的會員、權杖和組織權限檢查。登出清除瀏覽器內的擁有者 Cookie，已被複製的有效簽章仍有可能在期限內使用。請勿保存或分享請求標頭、瀏覽器 HAR、追蹤檔或密碼。

## 工作總覽與專案頁的讀取欄位

- `GET /api/me` 的 `providers` 顯示各服務是否具備此工作區的讀取設定。它不是連線健檢結果。Salesforce 入口使用 `providers.SALESFORCE` 判斷，實際請求另由後端驗證權限。前端不取得任何外部金鑰。
- `GET /api/briefing` 的 `items[].next_task` 為用來判斷下一步的工作名稱，可為空。首頁直接篩選 `late`、`confirm`、`progress` 和 `accept`。一項工作可符合多種條件。
- `projects[].customers` 為同專案下不重複的客戶名稱。`decision` 只採用本組織、本人擁有、有效、明確關聯專案的手動或模擬會議決議。`change` 是最近一筆相關變更決策，包含 `rid`、`proposal` 和 `reason`。缺少資料時回傳空陣列或空值。以群組查詢整理，沒有逐專案讀取資料庫。
- `GET /api/briefing/weekly` 沿用既有登入與專案篩選。前端以 `/projects?project=…&view=delivery` 指定顯示位置，進入工作或驗收時仍須授權。網址參數不具授權效果。
- 擁有者展示端點只對內建合成快照平移日期。一般工作區資料不會被重寫。

## 交期與發布準備

所有路徑以 `/api` 開始，沿用登入、會員角色及組織限定。主要欄位與[操作政策](28_Delivery_Review.md)一致。

| 呼叫 | 契約 |
|---|---|
| `GET /briefing` | 各 `projects[]` 新增 `delay` 與 `readiness`。無風險時 delay 為 null。若需確認，`estimated` 和 `days` 為 null。0 天代表可由緩衝吸收。tasks 提供 owner、overdue、requires、finish，roots 為起因工作 ID。 |
| `GET /tasks`、`POST /tasks`、`PATCH /tasks/{id}` | 預估完成日 `forecast_due` 用 YYYY-MM-DD，`remaining_days` 是 0 至 3650 的整數日曆天。PM 或管理員可設為 null 清空，修改時必填 revision。工作衝突 409，資料不合法 422。 |
| `POST /copilot` | 支援唯讀查詢 `get_delay_impact`，依 project 或 rid 限定可見專案。規則建議不改動資料。 |
| `POST /copilot/delay` | 傳入 project_id 及預設為 false 的 use_model。傳回 source 與至多三個中英建議。選用模型需服務、組織和功能開關均允許，否則 403。無權查看的專案 404，已無風險 409，無效模型回應 502。 |
| `GET /trace` | 各條件提供 project_id、approved、revised、ci、gaps 及對應提交。新增過期與政策缺口 jira_stale、github_stale、ci_expired、ci_policy。 |
| `GET /quality/{rid}` | ready 來自整個專案的 readiness，含 state、checks。每個檢查列出 key、state、reason、rid 或 task_id。state 為 blocked、pending、ready。歷史版本不開放發布。 |
| `POST /quality/release` | PM 或管理員提供 requirement_id、version_id、name、confirm。重新檢查當前版本及其所屬專案。缺證據、版本過時或未確認回 409，成功僅記錄該版本發布。 |

## 多案協調與分批試算

以下路徑均在 `/api` 下。沿用工作區登入與組織範圍。找不到或跨組織回 404，角色不符回 403，資料驗證失敗回 422，重複結案或修訂不符回 409。

| 介面 | 權限與資料 |
|---|---|
| `GET /briefing` | 成員可讀。新增 decisions 待決策、overlaps 成員週別與 tasks。需求的 source_checks 標出 Jira 或 GitHub 同步異常及資料過期。 |
| `GET /project-decisions?project_id=…` | 同組織成員可查未結與已結案紀錄。回傳 can_resolve、can_withdraw、revision。時間使用 UTC，決策日期與工作日期採工作區設定。 |
| `POST /project-decisions` | PM、Admin 提交 project_id、owner_id（同組織 PM 或 Admin 的會員 ID）、question、impact、due、options。文字欄每項 1 至 200 字元，方案需有 2 至 4 項且不同。已結案專案拒收。 |
| `POST /project-decisions/{id}/outcome` | 指定決策人提供 action=resolve、零起算的 choice、reason 及 revision。提出人或管理員撤回使用 action=withdraw 且 choice 留空。兩者皆寫入稽核。 |
| `POST /briefing/release-preview` | 成員唯讀試算。提交 project_id、requirements（1 至 200 個同案且不重複的需求 UUID）。回傳 checks、selected、excluded、shared 和 prerequisites。選擇整案仍須使用原本發布入口。 |
| `GET /briefing/weekly` | 延續日期及專案篩選。以當前資料列出未決事項與來源核對，以區間列出已選定或撤回的決策。跨案交期僅出現在整體週報。 |

## 2026-12-22 日常工作核對

以下路徑延用 `/api`，會員、角色與組織限制不變。回傳欄位均沿用原資料，不需資料表異動。

| 入口 | 使用方式 |
|---|---|
| `GET /tasks` | 各筆工作增加 `waiting_for`，只列未完成的前置任務 ID。已結束工作回空陣列。原始 `requires` 保留 |
| `POST /copilot` | 依問題區分逾期任務、今日到期、受阻或等待前置、待驗收、今日優先和變更。可用 `project` 或 `rid` 限定範圍。個人任務按指派，個人今日重點按負責或參與。回傳總數 `total` 及最多 12 筆 `sources`。日常規則查詢不需外部模型 |
| `GET /briefing` 及 `GET /briefing/weekly` | 需求列的 `request_owner` 是需求負責人，`owner` 可能是目前任務的負責人。週報在目前狀態列出待驗收需求，不限於優先行動前五筆 |
| `GET /meetings` 及 `POST /meetings` | 可用選填 `project` 專案名稱篩選或記錄會議，沿用本人私有範圍。指定找不到或無權使用的專案回 404。另行確認轉草稿才建立組織需求，沿用會議專案 |
| `GET /quality/{rid}` | 新增 `pass_blockers.SIT` 及 `pass_blockers.UAT`，按現有規則提示資料缺口。空陣列不代表已完成簽核。寫入時仍檢查角色、版本、證據、本人確認與重複簽核 |
| `GET /reports` | 摘要將 Jira 工單與任務逾期分開，無工單時明示未關聯。頁面 Excel 以最後成功套用的條件產生，條件修改後須重新套用 |

## 私人站的 AI 工作

需先通過擁有者登入、工作區會員驗證及東京區推論開關。限定指定工作區的 PM 和管理員。現有需求分析及重新分析沿用原本的分析 API。

| 操作 | 行為 |
|---|---|
| `POST /api/advice/preview` | 提供 `kind`、語言 `en` 與對應範圍。後端擷取授權內的資料，回傳 `id`、`context`。不推論。 |
| `POST /api/advice/{id}/confirm` | 僅接受明確的 `{"confirm_bedrock":true}`。以資料列鎖將預覽轉為待執行，回傳 202。重送同一識別碼不重複入列。 |
| `GET /api/advice/{id}` | 限同組織同會員查詢，回傳 `state`，只有 `done` 會提供 `result`。超過 15 分鐘或他人工作回傳 404。 |

`assistant` 使用 `question` 及選填的 `rid`、`project`。`focus` 與 `risk` 可指定同樣的範圍，`delay` 使用專案名稱。`weekly` 可選專案與起訖日期 `start`、`end`，輸出 `zh` 和 `en`。`impact` 接受需求識別碼及提案 `proposal` 或指定版本 `vid`、`previous`。`followup` 使用需求未答問題。`tests` 使用指定需求版本的驗收條件 `criteria`，輸出標題、前置條件、步驟及預期結果。其餘文字回傳於 `text`。

範圍與內容由伺服器建立，禁止傳入自訂模型、工具、提示詞或任意上下文欄位。預覽限制 48,000 位元組。常見網址、電子信箱及特定憑證格式會先遮蔽，仍須由使用者核對敏感內容。模型僅產生草稿，核准、驗收、寄送與外部寫入皆不自動執行。

## 從私人會議追蹤團隊任務

`POST /api/meetings/{did}/actions/{n}/task` 由會議建立者以 PM 或管理員身分呼叫。`n` 是 `GET /api/meetings` 回傳的 `summary.actions` 陣列位置，從 0 起算。原有外部文件仍須可讀。

| 操作 | JSON 必填欄位 | 結果 |
|---|---|---|
| 建立工作 | `confirm: true`、`title`、`assignee_id`、`due` | 負責人使用本工作區成員編號，排除唯讀者。日期格式為 YYYY-MM-DD。只分享確認後的任務欄位 |
| 連到既有工作 | `confirm: true`、`task_id` | 不得夾帶工作名稱、負責人或日期。原團隊任務維持原狀 |

兩者都可傳 `project_id`。已指定專案的會議只允許同案。回傳 `{"id":"任務編號"}`。同一待辦重送時沿用第一次的連結，改指定另一筆回 409。未確認或專案不合回 422。無寫入角色回 403。其他人的私人紀錄、失效紀錄與其他組織的資料回 404。

連結儲存於私人文件的 `metadata_json.tasks`。任務、建立歷程與連結一起提交。工作看板不附加逐字稿、私人會議編號或原始待辦欄位。新增時名稱會預填，送出前須移除不適合分享的內容。已完成的私人待辦只能連到現有任務。

`GET /api/meetings` 的每個待辦包含 `linked`，未連結為 `null`。連結後提供任務的 `id`、`title`、`owner`、`due`、`state`，摘要狀態跟隨看板。再用 `PATCH /api/meetings/{did}/actions/{n}` 改私人狀態會回 409。請從任務更新進度。`GET /api/tasks` 回傳本組織的 `projects` 名稱對照及每項任務的 `project_id`、`project`。

## 今日工作與查詢範圍

- `GET /api/briefing` 按需求整理，未綁需求的未完成任務各列一項。有多個任務時，顯示的下一步、連結、負責人和日期對應同一工作。專案 `nearest` 保留最近交期。
- `POST /api/copilot` 支援 `get_decisions` 與 `get_assigned_tasks`。前者查待決策，後者限指派給目前成員的未完成任務。選定需求時不帶入整個專案的決策。
- `POST /api/advice/preview` 的 `focus` 按所選範圍取今日事項。預覽不執行模型，正式送出沿用逐次確認流程。

## 2026-12-23 正式系統化改版

**整合中心**
- `GET /api/hub`（所有成員）回傳 `systems`（依 salesforce、confluence、jira、github 排序，含 `status` 為 `active` 或 `not_configured`、`last_sync`、中英文摘要）及最近 30 筆 `events`。事件由既有資料表推導，不新增資料表。內建連線的工作區第一次開啟，或重設後再開啟時，會以該工作區的 PM 或 Admin 身分對四個系統各同步一次，並記錄 `integration-init`，動態不會是空白。
- `POST /api/hub/{system}/sync`（PM、Admin）推進該系統的內建連線並回傳 `{"event"}`。沒有新資料時回 409「Nothing new to sync」，未連線回 409「Integration not connected」，其他角色回 403。
- `POST /api/hub/reset`（Admin）清除整合中心產生的客訴案件、規格頁、工單同步紀錄與儲存庫，已轉成的需求保留，回傳各系統移除筆數。下一次開啟整合中心或首頁時會重新自動同步一次。
- 事件的 `action` 為 `{"kind":"link","href",...}` 或 `{"kind":"post","path",...}`。post 成功後若回傳 `id`，前端導向該需求。

**登入與成員**
- `POST /api/access/token`：以 `ADMIN_TOKEN` 或邀請碼換發 12 小時 session，與登入共用每分鐘 20 次的頻率限制。API 不再直接接受永久金鑰作為 Bearer。
- 邀請碼 72 小時後失效。`POST /api/members/{id}/invite`（Admin）重新產生，舊碼立即失效。
- `DELETE /api/members/{id}`（Admin）停用成員並撤銷所有 session 與登入方式，不能停用自己或工作區擁有者。成員清單項目新增 `disabled`、`pending`。

**狀態判定**
- 逾期、開發完成、待驗收、受阻與完成統一由後端 `rc/state.py` 判定，工作總覽、風險、管理報表與 AI 助手共用。只有尚未完成的工作才算逾期；Jira 完成只代表開發完成，驗收仍以人工簽核為準。
- 工作區關閉 Jira 時，追溯與發布準備不再要求 Jira 工單關聯。

**分析與同步**
- AI 分析的文字欄位與清單數量有上限，格式檢查改為線性時間，超出時回 422。
- 分析失敗會保存模型原始輸出、用量和固定錯誤代碼（例如 `criteria_format`、`provider_timeout`）。`/recover` 會還原分析前的狀態。
- 內建工單編號改為 `SPEC-{需求編號×100＋版本}`，例如 `SPEC-202`。`sf-` 開頭的標籤保留給系統對帳使用。
