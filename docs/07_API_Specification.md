# REST API
[Swagger](http://localhost:8000/docs) 與 [OpenAPI JSON](http://localhost:8000/openapi.json) 由 FastAPI 產生。下表省略 /api。以 application/json 傳輸，除 health、accounts、demo-login 及使用獨立簽章的 jira/webhook 外皆需 Authorization Bearer。ID 使用 UUID，REQ-xxxx 是顯示編號。業務時戳為 UTC。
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
