# REST API
[Swagger](http://localhost:8000/docs) 與 [OpenAPI JSON](http://localhost:8000/openapi.json) 由 FastAPI 產生。下表省略 /api。以 application/json 傳輸，除 health、accounts、demo-login 外皆需 Authorization Bearer。ID 使用 UUID，REQ-xxxx 是顯示編號。業務時戳為 UTC。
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
建立需求後保留回傳的 id、revision。每次寫入使用最近回應的 revision，與歷史版本 number 分開。先 POST analyze，再根據 questions 回傳的 id 提交 answers，例如 {"revision":3,"answers":{"Q-1":"限本部門主管匯出 CSV"}}。核准與建單分別呼叫。舊 revision 回 409，重新讀取後核對差異。401 重新登入，403 權限不足，404 租戶內不存在，422 驗證失敗，502 上游查詢不可用。分析與建單業務失敗可返回 200，必須檢查 status 和 error。
## 外部契約
OpenAI [Responses 快速入門](https://developers.openai.com/api/docs/quickstart) 與 [Structured Outputs](https://developers.openai.com/api/docs/guides/structured-outputs) 對應 app/ai.py 的 responses.parse、text_format、store=False。API 金鑰在後端。提示詞位置 app/prompts/v1.txt。
Jira 採 [Cloud Basic Auth](https://developer.atlassian.com/cloud/jira/platform/basic-auth-for-rest-apis/) 的站點電子郵件與 API Token，僅供單一組織自行託管。[議題與建立欄位](https://developer.atlassian.com/cloud/jira/platform/rest/v3/api-group-issues/) 對應 v3 createmeta、ADF description、issue POST。依 [權限 API](https://developer.atlassian.com/cloud/jira/platform/rest/v3/api-group-permissions/) 檢查 BROWSE_PROJECTS、CREATE_ISSUES。[增強搜尋](https://developer.atlassian.com/cloud/jira/platform/rest/v3/api-group-issue-search/) 以 project 與 sf-版本 UUID 標籤在 search/jql 查回。搜尋可能有延遲，空集合需要人工核對。公開分發前評估 OAuth 3LO。
