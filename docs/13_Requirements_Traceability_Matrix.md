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

## Sprint 7–8 交付追蹤

R7、R8 對應 [PRD](01_Product_Requirements_Document.md)。故事及驗收分見 [03](03_User_Stories.md) 與 [04](04_Acceptance_Criteria.md)。/delivery 與 /sync 接在 /requirements/{rid} 後。交付分頁、清單側欄和角色隔離為 [Playwright 新增的三組](../frontend/e2e/delivery.spec.ts)，其餘對應 [pytest](../backend/tests/test_delivery.py) 及 [Vitest](../frontend/src/delivery.test.ts)。每項結果限本機測試。

|需求|故事|功能需求|API|驗收|測試案例及依據|結果|
|---|---|---|---|---|---|---|
|R7|US-021|FR-021 只讀取已連結工單|GET /delivery|AC-021|TC-021 · 交付分頁、test_read_fields_rbac_and_tenant|本機通過|
|R7|US-022|FR-022 分離開發、審核與驗收|POST /sync|AC-022|TC-022 · 交付分頁、test_stages_and_versions|本機通過|
|R7|US-023|FR-023 去重並阻擋舊狀態覆寫|POST /jira/webhook、/sync|AC-023|TC-023 · 交付分頁、test_scenario_events|本機通過|
|R8|US-024|FR-024 保留審核操作並提供五分頁|GET /requirements/{rid}、/versions/{number}|AC-024|TC-024 · 交付分頁|本機通過|
|R8|US-025|FR-025 合併需求稽核和工單歷史|GET /requirements/{rid}、/delivery|AC-025|TC-025 · 交付分頁、delivery.test.ts|本機通過|
|R8|US-026|FR-026 清單搜尋與快速篩選|GET /requirements|AC-026|TC-026 · 清單側欄、test_stages_and_versions|本機通過|
|R8|US-027|FR-027 快速同步、側欄與進度對帳|POST /sync|AC-027|TC-027 · 清單側欄、交付分頁|本機通過|
|R8|US-028|FR-028 保存雙語欄位與響應式側欄|GET /requirements、/delivery|AC-028|TC-028 · 清單側欄、delivery.test.ts|本機通過|
|R8|US-029|FR-029 依會員驗證讀取和操作|GET /delivery、POST /sync|AC-029|TC-029 · 角色隔離、test_read_fields_rbac_and_tenant、test_disable_jira_preserves_history|本機通過|
|R7|US-030|FR-030 HMAC、事件大小及組織驗證|POST /jira/webhook|AC-030|TC-030 · test_signed_events_and_replay|本機通過|
|R7|US-031|FR-031 排程、退避、限流和手動對帳|GET /delivery、POST /sync|AC-031|TC-031 · test_worker_lifespan、test_failure_retry_rate_limit_and_scheduler|本機通過|
|R7|US-032|FR-032 驗證專案、欄位及 Webhook 回讀|GET /delivery、POST /jira/webhook|AC-032|TC-032 · test_live_contract_and_rate、test_webhook_live_queues_then_reads|本機攔截通過，沙箱待驗證|
|R7|US-033|FR-033 依版本選擇與每工單排序|GET /delivery?issue_id、/requirements|AC-033|TC-033 · test_delivery_versions_and_clock_rollback|本機通過|
|R8|US-034|FR-034 以集合查詢取得快照|GET /requirements|AC-034|TC-034 · test_list_query_count|本機通過|

## RC 靜態需求追溯

表列測試位於 [pytest](../backend/tests/test_rc.py)，函式名統一加 test_ 前綴。[Playwright](../frontend/e2e/rc.spec.ts) 以跨模組流程覆蓋。權限、格線、無資料及雙語顯示由 [Vitest](../frontend/src/rc/rc.test.ts) 共用測試補強。

|迭代|故事|功能|主要 API（省略 /api）|驗收|測試與函式|範圍|
|---|---|---|---|---|---|---|
|S9|US-035|FR-035 GitHub|/repos、/links、/github/webhook|AC-035|TC-035 · github、github_live|本機／替身|
|S10|US-036|FR-036 持續整合|/ci、/ci/reports|AC-036|TC-036 · ci、release_evidence_is_current|本機／替身|
|S11|US-037|FR-037 動態追溯|/trace|AC-037|TC-037 · trace、release_evidence_is_current|本機／替身|
|S12|US-038|FR-038 變更分析|/impact/{rid}、/impact/verify|AC-038|TC-038 · impact|本機／替身|
|S13|US-039|FR-039 測試驗收|/quality/{rid}、/quality/sign|AC-039|TC-039 · quality|本機／替身|
|S14|US-040|FR-040 Salesforce|/crm/sync|AC-040|TC-040 · crm、sources_live|本機／替身|
|S15|US-041|FR-041 Confluence|/knowledge|AC-041|TC-041 · wiki、sources_live|本機／替身|
|S16|US-042|FR-042 會議|/meetings|AC-042|TC-042 · meeting、sources_live|本機／替身|
|S17|US-043|FR-043 風險|/risks|AC-043|TC-043 · risk|本機／替身|
|S18|US-044|FR-044 Copilot|/copilot|AC-044|TC-044 · copilot、optional_function_calling|本機／替身|
|S19|US-045|FR-045 管理報告|/reports|AC-045|TC-045 · reports|本機／替身|
|S20|US-046|FR-046 發行|/demo/{code}、/evaluation|AC-046|TC-046 · demo、evaluation_isolated、rate_limits_and_headers|本機／替身|

本表追蹤本產品開發。受管專案證據請進入 [動態矩陣](http://localhost:5173/trace)，受管資料不混入本產品 CI。

## 工作區與私用試點

|故事與需求|驗收條件|測試與證據|結果|
|---|---|---|---|
|US-047／FR-047 工作區登入|AC-047 空白組織、邀請啟用與登出|TC-047 [後端](../backend/tests/test_work.py)、[瀏覽器](../frontend/e2e/work.spec.ts)|本機通過|
|US-048／FR-048 分派追蹤|AC-048 組織隔離、負責人權限、受阻與版本衝突|TC-048 同上及[操作指南](25_Team_Workspace.md)|本機通過|
|US-049／FR-049 私用部署|AC-049 關閉示範與註冊、網站限主機內部位址、套件校驗|TC-049 [部署測試](V1_TEST_REPORT.md)、[實機程序](26_AWS_Pilot.md)|本機通過，AWS 待驗證|
|US-050／FR-050 無伺服器分析|AC-050 背景工作去重、角色再驗證、頁面自動更新|TC-050 [後端](../backend/tests/test_serverless.py)、[瀏覽器](../frontend/e2e/serverless.spec.ts)|本機通過|
|US-051／FR-051 無伺服器試點|AC-051 網站預設關閉、資料庫權限隔離、重複遷移|TC-051 [Lambda 測試](../infra/test_serverless.py)、[實機程序](27_AWS_Serverless.md)|本機通過，AWS 待驗證|


## TPM 工作流程增量

| 需求 | 來源 | 驗證 |
|---|---|---|
| TPM-01 三選單、摘要、可點指標 | Nav、Focus、briefing | brief.test、focus.spec、test_briefing |
| TPM-02 需求清單及 AI 四區 | BriefGrid、Fields、Review | delivery.spec、flow.spec、focus.spec |
| TPM-03 變更影響及人為決策 | ChangeReview、tpm、impact | test_tpm、tpm.spec |
| TPM-04 計畫、工作、前置阻擋 | ProjectPanel、tpm、work | test_tpm、test_work、tpm.spec |
| TPM-05 驗收狀態與證據 | Checklist、trace、quality | test_tpm、rc.spec、tpm.spec |
| TPM-06 助手與雙語週報 | Assistant、CopilotTools、copilot、briefing | test_briefing、focus.spec、雲端列印檢查 |
| TPM-07 已確認的開發成果 | connectors、trace、ProjectPanel | rc.spec、既有 GitHub 契約測試 |
| TPM-08 持久示範及存取隔離 | serverless.yaml、aws_entry、showcase | ZIP 隔離驗證、實站雙工作階段與 403、404 |
| TPM-09 擁有者帳號與現場展示 | owner_gate、OwnerLogin、Portfolio、open-owner.ps1 | test_owner_gate、data.test、owner.spec、AWS 登出及跨分頁鎖定 |
| TPM-10 三項主選單、舊網址及身分限制 | App、Nav、Access、main、owner_gate | focus.spec、owner.spec、work.spec、test_owner_gate |
| TPM-11 四項指標、四區分析、專案五頁及週報 | Today、New、Review、ProjectPanel、Assistant、briefing | Today.test、focus.spec、tpm.spec、test_briefing |
| TPM-12 五個隔離情境及相對日期 | workday、preview、seed | test_workday、[畫面比較](screenshots/workday/index.html)、[驗證結果](Workday_UX.md) |
| TPM-13 公開原始碼、私用站自動更新 | ci.yml、setup-delivery.ps1、deploy.py | test_deploy、test_serverless、GitHub Actions、擁有者入口驗證 |
| TPM-14 交期影響、平行緩衝、相依及權限 | delay、work、briefing、copilot、ProjectPanel、DelayImpact | test_delay、delivery-impact.spec、rc.spec |
| TPM-15 專案發布條件和最新 CI | trace、readiness、quality、providers、brief、Quality | test_release_gate、test_rc、brief.test、rc.spec |
| TPM-16 AI、建單與程式交付驗證 | ai、jira、connectors、providers | test_analysis_contract、test_ai、test_jira、test_delivery、[實際驗證範圍](28_Delivery_Review.md) |
| TPM-17 既有站台升級、結構核對、失敗回復及版本一致性 | aws_schema、aws_entry、upgrade_backend、deploy、vite.config | test_serverless.py、test_deploy.py、[維護及線上核對](27_AWS_Serverless.md) |
| TPM-18 保留舊登入及自訂密碼切換 | owner_password、owner_gate、owner_settings、open-owner、OwnerLogin | test_owner_gate、test_deploy、owner.spec、兩個本機唯讀檢查 |
| TPM-19 私人站限指定信箱、切換時撤銷舊登入、重設保留身分 | owner_password、owner_gate、owner_settings、open-owner、App、OwnerLogin | test_owner_gate、owner.spec 的桌機和手機流程、[私人站說明](27_AWS_Serverless.md) |
| TPM-20 跨案交期重疊、指派決策與中英文週報 | coordination、briefing、Coordination、DecisionDesk | test_coordination、Coordination.test、coordination.spec |
| TPM-21 來源異常提示與分批發布試算 | trace、briefing、readiness、BatchPreview | test_coordination、test_delivery、coordination.spec |
| TPM-22 Bedrock 異常工具回應拒收 | ai.bedrock_result | test_coordination 的截斷、工具名稱與多次呼叫案例 |
| TPM-23 專案決策資料升級與執行權限 | 0265dab31ff8、aws_schema、aws_entry、upgrade_backend | test_deploy、infra/test_serverless、[研究與功能邊界](29_TPM_Field_Review.md) |
| TPM-24 工作介面精簡、工作區資料說明、工單編號與模擬對帳 | App、Settings、store、Dashboard、Review、DeliveryGrid、DeliveryPanel | serviceLabels.test、focus.spec、flow.spec、delivery.spec、owner.spec，涵蓋雙語、失敗後重試及權限隔離 |
| TPM-25 擁有者明確確認、東京區 Nova 需求分析與重新分析（無每日上限） | requests、workflow、nova、ai、bedrock_bridge、New、Review | test_owner_nova、test_bedrock_bridge、owner-bedrock.spec、[部署與停用](27_AWS_Serverless.md) |
| UX-01 首頁優先工作、按權限搜尋與週報核對 | 獨立本機提案，尚未套用於產品 | [逐頁檢查與原版比較](30_TPM_Usability_Review.md)，47 項檢查 × 4 種畫面配置 × 2 版 |
| UX-02 工作優先序、前置任務、交期與獨立驗收 | 本機提案，保留既有權限與外部工具清單 | [逐頁複查與測試](31_TPM_Workflow_Review.md)，15 個查詢、跨組織比對、三種尺寸的工作來源與驗收連結 |
| UX-03 需求連結、報表範圍、週報保護、專案會議及角色提示 | 獨立本機檢查版，未套用正式程式 | [28 個入口及操作證據](32_TPM_End_to_End_Review.md)，兩版各 224 次載入、12 條操作情境、36 組查詢，另驗證單案匯出與失敗復原 |
| UX-04 日常介面精簡，低頻工具依權限展開 | App、Today、Focus、WatchList、Coordination、Dashboard、BriefGrid、Assistant、CopilotTools、Advanced | Today.test、Coordination.test、focus.spec、coordination.spec、rc.spec。產品 Vitest 27 項與 Playwright 28 項通過。[畫面比較與操作位置](Workday_UX.md) |

## TPM 每日工作複查

| 需求 | 變更範圍 | 測試 |
|---|---|---|
| UX-05 跨頁核對、範圍一致與私人會議 | Workspace、Tasks、Overview、Sources、ProjectPanel、meetings、work、briefing、risk、reports、copilot | test_meeting_scope、test_tpm_consistency、focus.spec、rc.spec，另有 [28 個入口與驗證紀錄](33_TPM_Daily_Workflow_Audit.md) |
| UX-06 驗收前提示、角色標籤及時間 | quality、Quality、Grid、Intelligence、Settings、Dashboard | test_signoff_guidance、rc.spec、flow.spec，手機驗收、角色變更取消和本機時間核對 |
| AI-01 私人工作區逐次預覽與送出，無每日上限 | advice、nova、aws_entry、bedrock_bridge、BedrockAdvice、Assistant、Highlights、ProjectPanel、Trace、ChangeReview、Quality、CopilotTools | test_advice、test_bedrock_bridge、BedrockAdvice.test、owner-bedrock.spec |
| UX-07 今日優先事項與任務來源一致 | briefing、copilot、advice、Today、Highlights、Assistant、CopilotTools、Tasks | test_tpm_followup、Today.test、tpm-handoff.spec。驗證逾期、同日受阻、待決策、個人篩選與切換問題 |
| UX-08 私人會議待辦與團隊工作分離 | meetings、work、tpm、Sources、MeetingTask、Tasks | test_tpm_followup、tpm-handoff.spec。確認後新增或連結、避免重送、驗證跨組織與角色限制，見[逐頁複查](34_TPM_Workflow_Check.md) |
| INT-OAUTH 本機 Jira 授權、租戶與專案限制、權杖輪替及 GitHub 同步 | jira_connect、jira_oauth、jira_oauth_store、jira_client、jira_read、sync、providers | test_jira_oauth、test_jira_scoped、test_rc，見[設定與維護](35_Jira_OAuth.md) |
| INT-LOCAL 隔離工作區本機推論及交付前置驗證 | ollama、ai、requests、workflow、store | test_local_inference 驗證環境限制、模型身分、來源與錯誤輸出。實際推論與分支 CI 證據見本機驗證紀錄，不等同人工簽核。 |

## 2026-12-26 · 私人站交付驗證

| 驗證目標 | 證據 | 結果 |
|---|---|---|
| 限制真實串接的工作區及讀取範圍 | backend/tests/test_delivery_bridge.py、AWS 未登入檢查 | 隔離測試通過 |
| 保留模型輸出並驗證前提、操作及預期結果 | backend/tests/test_owner_nova.py、AWS 重新分析 | 通過，缺欄位仍會被拒絕 |
| 人工核准後建單、版本對帳 | Jira 專案查詢、同版標記查詢 | 一筆工單 |
| 追蹤程式版本及測試結果 | 私人 PR、Actions、站內同步 | CI 通過，正式驗收待完成 |

### 2026-12-26 私人站定版複核

|驗證對象|證據|發布判讀|
|---|---|---|
|隔離報表需求第 6 版|Jira 唯一工單、人工確認的 PR、CI 13 項通過，另測 5 項匯出行為通過|工單仍在初始狀態，CI 成功不能代替驗收|
|SIT 與簽核限制|線上驗收頁 3/6 通過、3 項受阻，通過按鈕停用|缺少實際登入、下載及拒絕訊息證據，正式 UAT 待辦|
|重跑一致性|修正前同庫重跑 17/19，隔離組織後同庫連續兩輪各 19/19|詳見[開發進度](../DEVELOPMENT_STATUS.md)的重跑問題|
|私人站工作區隔離|test_private_workday_is_isolated 驗證重複初始化、五專案、四項指標、Jira 與 GitHub 隔離|情境資料不列入實際交付成果|
|跨案人員與交付情境|Coordination.test.ts、test_workday_activities 驗證同名成員隔離、跨案交期、決策與缺陷|限情境工作區，不能視為真人驗收|
|定版排程、追溯、助理與登入|test_workday_final、test_workday_activities、Assistant.test.ts、session.test.ts|核對工作區來源、手動交期、快速問答、登入相容性。模型品質與冷啟動耗時另行驗證。|
