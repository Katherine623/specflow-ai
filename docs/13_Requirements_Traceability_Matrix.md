# 需求追溯矩陣
API 前綴為 /api，/analyze、/decision、/jira、/preview、/review、/reconcile、/versions 接在 /requirements/{rid} 後。TC 與 AC 同號，分組對應 frontend/e2e/flow.spec.ts 的測試標題。結果為本機自動化，所有真人驗收均待驗證。
|需求|故事|功能需求|API|驗收|測試案例與 Playwright 分組|實測結果|
|---|---|---|---|---|---|---|
|R1|US-001|FR-001 新增含有效原文的草稿|POST /requirements|AC-001|TC-001 · review and delivery|Mock 通過|
|R1|US-002|FR-002 驗證文字去空白後非空|POST /requirements|AC-002|TC-002 · review and delivery|Mock 通過|
|R2|US-003|FR-003 編輯摘要後保存人工快照|PATCH /review|AC-003|TC-003 · review and delivery|Mock 通過|
|R3|US-004|FR-004 有 Blocking 時封鎖決策|POST /decision|AC-004|TC-004 · review and delivery|Mock 通過|
|R2|US-005|FR-005 保存答覆後重新分析|POST /analyze|AC-005|TC-005 · review and delivery|Mock 通過|
|R4|US-006|FR-006 核對最新需求狀態|POST /jira|AC-006|TC-006 · review and delivery|Mock 通過|
|R4|US-007|FR-007 建單並記錄 Key 與 URL|POST /jira|AC-007|TC-007 · review and delivery|Mock 通過|
|R4|US-008|FR-008 同一版本唯一意圖及 revision 防護|POST /jira|AC-008|TC-008 · review and delivery|Mock 通過|
|R3|US-009|FR-009 修訂已核准版本回到待審|PATCH /review|AC-009|TC-009 · review and delivery|Mock 通過|
|R5|US-010|FR-010 依組織限定查詢|GET /requirements/{rid}|AC-010|TC-010 · organizations, roles, KPI and filters|Mock 通過|
|R5|US-011|FR-011 後端拒絕寫入|PUT /requirements/{rid}|AC-011|TC-011 · organizations, roles, KPI and filters|Mock 通過|
|R2|US-012|FR-012 先提交原始輸入再分析|POST /analyze|AC-012|TC-012 · failure preservation and reconciliation|Mock 通過|
|R4|US-013|FR-013 Unknown 禁止未對帳重試|POST /reconcile|AC-013|TC-013 · failure preservation and reconciliation|Mock 通過|
|R1|US-014|FR-014 讀取最新保存內容|GET /requirements/{rid}|AC-014|TC-014 · review and delivery|Mock 通過|
|R1|US-015|FR-015 租戶內計算 KPI|GET /dashboard|AC-015|TC-015 · organizations, roles, KPI and filters|Mock 通過|
|R3|US-016|FR-016 保留不同版號的快照|GET /versions/{number}|AC-016|TC-016 · review and delivery|Mock 通過|
|R2|US-017|FR-017 標示推論與未知|GET /requirements/{rid}|AC-017|TC-017 · review and delivery|Mock 通過|
|R3|US-018|FR-018 原始輸出獨立保存|GET /requirements/{rid}|AC-018|TC-018 · review and delivery|Mock 通過|
|R4|US-019|FR-019 預覽後明確確認才呼叫|GET /preview|AC-019|TC-019 · review and delivery|Mock 通過|
|R6|US-020|FR-020 提供雙 Mock 與免費範例|GET /examples|AC-020|TC-020 · review and delivery + Mock example 2–5|Mock 通過|

## 補充證據
- test_requests.py 核對總數、企業隔離、Viewer 寫入、Engineer 回饋。
- test_ai.py 檢查引文、Blocked 核准、分析故障及人工快照。
- test_jira.py 驗證五條分支、重試與版本唯一性。test_contracts.py 驗證 HTTP 契約、舊 revision、遠端已成功但本地失敗的恢復。
- test_auth.py 檢查角色及正式模式登入限制。test_evaluation.py 僅用合成資料驗證評估匯入，不作為人工評分。
- 真實雲端讀寫、企業身分、語義正確性、使用者滿意度與營收影響無結果。
