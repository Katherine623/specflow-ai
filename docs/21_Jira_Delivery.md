# Jira 交付追蹤與唯讀沙箱驗證

## 本機操作

1. 既有 Docker 環境先備份 PostgreSQL，保留 credentials 與 pgdata。依 [README](../README.md) 啟動，確認以下命令均成功。

```powershell
docker compose config --quiet
docker compose ps
docker compose exec -T backend alembic current
docker compose exec -T backend alembic check
docker compose exec -T backend python -m app.jira_probe
```

2. 目標 revision 為 `78bd670f2a43`，Mock 檢查應回報 11 個正規化欄位，狀態類別另有名稱與鍵值。這一步不連外。進入[需求清單](http://localhost:5173/requirements)，使用 Demo A 的 PM，點已連結工單旁的詳情按鈕。依[手冊](17_User_Manual.md)切換情境、同步及檢查時間軸。
3. 可在隔離測試庫重播官方格式的簽章、過期事件、限流、重試和 Live 欄位契約。以下命令從專案根目錄執行，使用容器內的 pytest 暫存 SQLite。Live 測試僅以本機 httpx.MockTransport 回應，驗證發出的請求都是 GET。

```powershell
docker compose exec -T backend python -m pytest -q tests/test_delivery.py -p no:cacheprovider
```

## 設定和失敗處理

|伺服器設定|預設或用途|
|---|---|
|JIRA_MODE、JIRA_READ_ENABLED|mock、false。Live 讀取需另開兩項並關閉 Demo，既有建單權限和人工確認維持原流程|
|JIRA_WORKER_ENABLED|true。改為 false 會暫停排程、背景重試與 Live 事件消化。仍可手動讀取。佇列留在資料庫，重新啟用後繼續|
|JIRA_SYNC_INTERVAL_SECONDS|900，最小 30。背景每 5 秒掃描到期工作，批次上限 25 張，實際到達時間受排隊和上游回應影響|
|JIRA_TIMEZONE|Asia/Taipei。以該地日曆日計算逾期，前端時間以裝置所在時區顯示|
|JIRA_TEST_STATUSES、JIRA_BLOCKED_STATUSES|以逗號分隔的 Jira 狀態名稱，忽略大小寫。優先判斷完成類別，再依待測試、阻擋、進行中、待辦分類|
|LIVE_ORG|預設 primary，單一部署只啟用一組 Live 站點、專案和租戶。其他組織維持 Mock|
|JIRA_WEBHOOK_SECRET|預設空白，對外接收路徑回 503。Mock 情境使用記憶體內一次性密鑰|
|JIRA_WEBHOOK_ORG|僅 Demo 的簽章接收端使用，預設 a。正式環境固定讀 LIVE_ORG|

網路失敗、408、帶有效 Retry-After 的 429 或 5xx 最多安排三次短間隔重試，基準 15、30、60 秒，另加 0–5 秒隨機延遲。若 Jira 給出更長的 Retry-After，依該下限延後。429 未提供有效秒數時跳過短間隔重試，暫停至下次定期同步，同組織同一 Live 專案共用冷卻時間。短間隔重試用盡後回到定期同步。401、403、404 應先核對憑證、專案及工單權限。讀取舊資料或相同更新時間但內容衝突時保留原有快照。參考 [Jira Cloud 限流政策](https://developer.atlassian.com/cloud/jira/platform/rate-limiting/)。

## 取得授權後的沙箱檢查

本階段未執行實際連線。請先取得站點、測試工單、憑證用途和網路範圍的授權。準備隔離環境與 Jira Cloud 沙箱內的既有工單。不要在展示環境中直接切換正式租戶。檢查程序不需要新建工單或建立外部 Webhook。

1. 在隔離的後端執行環境注入 APP_ENV=production、DEMO_LOGIN=false、AI_MODE=mock、JIRA_MODE=live、JIRA_READ_ENABLED=true、JIRA_WORKER_ENABLED=false、LIVE_ORG=primary。設定 JIRA_BASE_URL 為 https 的單一 atlassian.net 站點根網址，JIRA_PROJECT_KEY 為沙箱專案代碼。透過受管的秘密設定注入 JIRA_EMAIL、JIRA_API_TOKEN。請勿把實值貼入命令、前端、需求欄位、日誌或 Git。若另啟完整服務，依 README 設定獨立 ADMIN_TOKEN。
2. 使用僅能瀏覽該測試專案與該工單的帳號。CLI 直接存取站點的 REST v3，採用與此網址相容的 [API token 驗證方式](https://developer.atlassian.com/cloud/jira/platform/basic-auth-for-rest-apis/)。此版本未整合 OAuth 3LO 或經不同閘道的權杖。
3. 於已注入設定的後端目錄執行下列命令。將 SF-7 換成獲准讀取的沙箱 Key。命令只印出檢查項目或安全錯誤代碼，失敗以非零代碼結束。

```powershell
python -m app.jira_probe --live --key SF-7
```

4. 依序確認 GET myself、project/{key}、mypermissions 的 BROWSE_PROJECTS 以及 [GET issue/{issueIdOrKey}](https://developer.atlassian.com/cloud/jira/platform/rest/v3/api-group-issues/#api-rest-api-3-issue-issueidorkey-get) 成功。專案代碼、工單 Key 與回傳值均須一致。既有設定頁的建單連線檢查還會驗證 CREATE_ISSUES，不適合拿來判斷唯讀帳號是否可用。
5. 若沙箱已具備由原流程連結的 Live 工單，在取得額外操作授權後進行本機手動同步，逐欄比對 Jira 畫面。確認遠端沒有新增評論、轉換狀態或異動工單，需求 revision、核准與 UAT 保持原狀。若沒有已連結工單，只做 CLI 驗證，勿為測試另行建單。再於獲准的環境開啟背景工作驗證一次到期回讀。
6. 僅在有獨立授權的受管 HTTPS 接收端驗證真實 Webhook。依 [Atlassian 管理員 Webhook](https://developer.atlassian.com/cloud/jira/platform/webhooks/) 設定專案範圍、issue_updated、包含內容及專用秘密。由後端接收 POST /api/jira/webhook。代理需保留原始內容、X-Hub-Signature、X-Atlassian-Webhook-Identifier。比對受控事件、重送次數、回讀紀錄與 Jira，30 秒以上延遲須留意佇列和限流。不要開放本機連接埠或建立公開隧道。
7. 保留遮蔽後的測試時間、結果、同步序號及異常原因。關閉讀取和背景工作、清除受測環境的秘密注入，依管理流程處理測試憑證。任何外部設定異動均需另行授權。

## 尚待企業確認

需驗證自訂狀態對應、工單層級安全性、真實網路延遲、限流、Webhooks 和日誌保存期限。此版僅追蹤已連結工單和實際讀到的狀態，未匯入整站工單或全量 changelog。正式推廣前應驗證多執行個體負載、佇列告警及人工驗收紀錄。
