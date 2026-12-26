# v1 外部整合與驗證紀錄

> 歷史紀錄 · 2026-12-21 · 1.0.0-rc.1。下文的版本、測試與連線狀態以當時環境為準。現況見[作品實測證據](Portfolio_Evidence.md)。

**當時的整合基準**。2026-12-21 已用 GitHub CLI 唯讀取得公開 PR 與工作流程，於隔離工作區核對 SHA、確認關聯及阻擋發布。詳細範圍與申請程序見[交付驗證紀錄](28_Delivery_Review.md)。其他外部 API 僅做本機 Mock、攔截式契約或替身測試。未安裝 GitHub App、未接收外部 Webhook、未進入企業租戶，也未發送客戶資料、呼叫付費模型或建立雲端資源。

## 現行設定補充 · 2026-12-26

使用服務端設定，憑證以密鑰管理服務或受保護的環境變數注入。下方是各介接的測試程序，並非已全部通過。實際連線結果以[證據表](Portfolio_Evidence.md)為準。

| 服務 | 設定與範圍 |
|---|---|
| Jira Cloud | `JIRA_MODE=live`、`JIRA_BASE_URL`、`JIRA_PROJECT_KEY`，另設 `JIRA_EMAIL` 和 `JIRA_API_TOKEN` 或使用 [Windows OAuth](35_Jira_OAuth.md)。建單前先檢查實際模式。 |
| OpenAI | `AI_MODE=openai`、`OPENAI_API_KEY`、`OPENAI_MODEL`。 |
| Ollama | `APP_ENV=development`、`DEMO_LOGIN=false`、`AI_MODE=ollama`，限制 `LIVE_ORG`。本機必須已有 `llama3.2:latest`。 |
| Amazon Bedrock | 私人站使用專用推論服務，詳見 [AWS 說明](27_AWS_Serverless.md)。 |

## 共用邊界

1. 複製 [.env.example](../.env.example) 的欄位名稱，機密交由後端程序或受管密鑰注入。勿將實值放入 Git、瀏覽器、OneDrive 或診斷截圖。新整合的 token 與 GitHub Webhook secret 支援同名加 `_FILE` 的容器內路徑。不要將解析後的 Compose 環境輸出至日誌。
2. 預設沒有 .env 即可離線示範。在 **另行授權的隔離沙箱** 使用 APP_ENV=production、DEMO_LOGIN=false，Admin 初始化令牌至少 32 字元。LIVE_ORG 預設 primary。依個別服務開啟唯讀開關，只授予測試租戶與測試資源。整合服務頁列出設定、模式、間隔與入口，密鑰不在網頁維護。顯示有設定不代表授權成功。
3. 先走 Mock，核對 [契約測試](../backend/tests/test_rc.py)。Live 首次測試先停背景工作，透過 UI 選 Live 並指定測試對象。保留時間、使用者角色、狀態碼、回傳結構與遮蔽後的來源識別。檢查逾時、撤權、無資料、429，禁止以 Mock 結果補空。驗證後關閉開關並撤銷測試權杖。
4. 若未獲另行核准，不執行對外寫入、付費操作或開放端點。下列步驟供授權後複驗。

## 各服務操作

|服務|後端設定及限制|沙箱驗收條件|
|---|---|---|
|GitHub App|GITHUB_READ_ENABLED、GITHUB_REQUIRED_WORKFLOWS（必要工作流程名稱）、GITHUB_REPOSITORIES（逗號分隔 owner/repo，無空格）、GITHUB_INSTALLATION_TOKEN。限 Metadata、Contents、Pull requests、Actions 必要讀權限。由外部程序更新短效[安裝權杖](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/generating-an-installation-access-token-for-a-github-app)。SELF_REPOSITORY 和本平台固定名稱歸內部。|指定一個允許的測試庫，再選另一未允許庫驗證拒絕。比對[PR 與檔案](https://docs.github.com/en/rest/pulls/pulls)、[執行](https://docs.github.com/en/rest/actions/workflow-runs)和[工作](https://docs.github.com/en/rest/actions/workflow-jobs)的 PR 號、審查、SHA、attempt、duration 與成品摘要。未確認候選不算交付。|
|GitHub 事件|GITHUB_WEBHOOK_SECRET 驗證 [X-Hub-Signature-256](https://docs.github.com/en/webhooks/using-webhooks/validating-webhook-deliveries) 的原始位元組。POST /api/github/webhook 只排入重讀，不套用事件中的狀態。Demo 依 GITHUB_WEBHOOK_ORG。|先以 pytest -k test_github 做本機重送。取得授權後僅透過受控接收器驗證 push、pull_request、pull_request_review 和 workflow_run。修改本文應得 401，同一 delivery 或摘要只排一次，舊事件觸發讀最新快照。|
|Jira|沿用 JIRA_MODE、JIRA_READ_ENABLED、JIRA_BASE_URL、帳號、token 與專案限制。保留建單前預覽和人工確認。|用 `docker compose exec -T backend python -m app.jira_probe` 做 Mock 欄位檢查。唯讀沙箱照 [Jira 程序](21_Jira_Delivery.md)，核對已知工單與狀態，禁止自行建立遠端議題。|
|Salesforce|SALESFORCE_READ_ENABLED、SALESFORCE_URL（https 的 my.salesforce.com 子網域）、SALESFORCE_VERSION、SALESFORCE_ACCESS_TOKEN。[OAuth Bearer](https://developer.salesforce.com/docs/platform/api-rest/guide/intro-oauth-and-connected-apps.html) 由授權系統供給並輪替。用 [REST Query](https://developer.salesforce.com/docs/atlas.en-us.api_rest.meta/api_rest/resources_query.htm) 讀 Case、Account、Contact、Opportunity 所需欄位。|Admin 手動同步，核對建立／更新時間、狀態、關聯與優先級。重讀同一批，無異動時 changes 應為 0。核對 LastModifiedDate 邊界及完整重讀。先核准可向本組織全體會員顯示的 CRM 欄位。|
|Confluence|CONFLUENCE_READ_ENABLED、CONFLUENCE_CLOUD_ID、CONFLUENCE_MEMBER_ID、CONFLUENCE_TOKEN。使用 [OAuth 3LO](https://developer.atlassian.com/cloud/confluence/oauth-2-3lo-apps/) 委派頁面讀權與 [v2 page](https://developer.atlassian.com/cloud/confluence/rest/v2/api-group-page/)，對應本機會員 UUID。|指定已授權 page ID 匯入，核對標題、正文與版號。另一會員不可見。頁面改版、撤權、刪除或失聯時應排除，重新匯入最新版後再查。可留本機文件草稿，publish 拒絕遠端寫入。|
|Teams|GRAPH_READ_ENABLED、GRAPH_MEMBER_ID、GRAPH_TOKEN。委派使用者需有合適的會議逐字稿讀取權限，參考 [Graph callTranscript](https://learn.microsoft.com/en-us/graph/api/calltranscript-get?view=graph-rest-1.0)。|Admin 指定已同意的 meeting ID 與 transcript ID，逐次確認同意。核對 VTT、待辦與未知值，再由不同會員查詢應不可見。取消權限後不再傳回原文。不得發信或傳送 Teams 訊息。|
|OpenAI|既有需求分析使用 AI_MODE=openai、OPENAI_API_KEY、OPENAI_MODEL，可能送出原文及答覆。另設 COPILOT_MODEL_ENABLED=true 才可逐次同意[函式呼叫](https://developers.openai.com/api/docs/guides/function-calling)，只以匹配的白名單詞選工具。|先用 pytest -k optional_function_calling 核對工具名稱、空參數及拒絕越權。經預算與資料核准後才測合成輸入，核對模型、用量與延遲。後端獨立決定租戶、角色和需求 ID。|
|向量檢索|PGVECTOR_ENABLED=true 且已安裝 [pgvector](https://github.com/pgvector/pgvector)。本機 PostgreSQL 16 已測，部署預設關閉。|由管理員在隔離庫啟用 vector，查雙語、私人文件及撤權。無擴充時改用 Python 餘弦與關鍵詞。向量儲存使用 JSON，未建 ANN 索引。|

## 操作限制

- GitHub 排程跟隨 Jira worker 啟動，兩個 WORKER_ENABLED 開關均須開啟，預設 GITHUB_SYNC_SECONDS=900。每輪至多 4 個庫，失敗保留最近成功資料，按指數退避、抖動及上游限流重試。單次只取最近 12 個 PR 與 12 次執行、50 個提交，以及最多 100 個分支、貢獻者或各 PR 檔案等。Jobs、Artifacts 未完整翻頁。超出快照的證據應人工核對，不能推斷已完成。
- 外部登入、權杖核發及續期由部署方管理。Confluence 與 Graph 限單一委派會員且重新驗證，網路成本隨文件數成長。已確認分享的需求草稿有獨立生命週期。來源撤權後，仍需資料管理員依規處理既有副本及備份。
- Salesforce 針對案件關聯匯入，未提供全量 CRM 鏡像或寫回。大型商機查詢需再做批次分割。GitHub 和 CRM 目前採組織範圍的閱讀權，僅適用該組織全員可以閱讀的測試資料。
- 未啟用遠端自動修改、發布、合併、推送或發信。既有 Jira Live 建單仍有獨立的人工確認，這輪未執行。
