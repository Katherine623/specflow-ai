# 資料庫關聯
```mermaid
erDiagram
  organizations ||--o{ organization_memberships : includes
  users ||--o{ organization_memberships : joins
  organizations ||--o{ customers : owns
  organizations ||--o{ projects : owns
  organizations ||--o{ requirements : scopes
  customers ||--o{ requirements : submits
  projects ||--o{ requirements : groups
  users ||--o{ requirements : owns
  requirements ||--|{ requirement_versions : snapshots
  requirements ||--o{ ai_analyses : generates
  ai_analyses o|--o{ requirement_versions : basis
  ai_analyses ||--o{ ai_usage_logs : meters
  requirement_versions ||--o{ clarification_questions : asks
  requirement_versions ||--o{ functional_requirements : contains
  functional_requirements ||--o{ acceptance_criteria : verifies
  requirement_versions ||--o{ risk_assessments : assesses
  requirement_versions ||--o{ approval_records : decides
  requirement_versions ||--o| jira_issues : deduplicates
  jira_issues ||--o| jira_snapshots : tracks
  jira_issues ||--o{ jira_sync_runs : reads
  jira_issues ||--o{ jira_webhook_events : receives
  jira_issues ||--o{ jira_status_history : changes
  jira_sync_runs ||--o| jira_status_history : records
  users o|--o{ jira_sync_runs : initiates
  organizations ||--o{ jira_snapshots : scopes
  organizations ||--o{ jira_sync_runs : scopes
  organizations ||--o{ jira_webhook_events : scopes
  organizations ||--o{ jira_status_history : scopes
  requirements ||--o{ integration_events : records
  requirements o|--o{ audit_logs : traces
  requirements ||--o{ user_feedback : receives
  users ||--o{ approval_records : signs
  users ||--o{ user_feedback : comments
```
UUID 主鍵與 UTC 時戳共用。全域使用者透過唯一的組織會員關聯取得角色，業務表均含 organization_id。需求顯示編號限租戶唯一。版本以需求與序號唯一，保存輸入快照和人工結果，ai_analyses 保存獨立原始輸出。每版本最多一筆 Jira 意圖，重試與對帳事件另存。FR 代碼在版本內唯一，驗收條件以外鍵連回 FR。

## Sprint 7–8 交付表

|資料表|關聯與限制|用途|
|---|---|---|
|jira_snapshots|issue_id 唯一，含 organization_id|每張已建單工單的一份最新快照、階段、同步狀態、最後成功時間、下次排程、失敗次數、限流及同步序號|
|jira_sync_runs|issue_id 與 ordinal 聯合唯一，actor_id 可空|每次讀取的來源、結果、異動欄位名稱、錯誤碼、重試與遠端時間。背景工作無人工操作人|
|jira_webhook_events|組織內 event_id、body_digest 分別唯一|識別碼、內容摘要、事件時間、處理狀態及重複次數。不保存事件原文、授權標頭或簽章|
|jira_status_history|issue_id 和 run_id 連回已建單版本及該次同步|首筆及後續狀態或狀態類別改變，含前一狀態、目前狀態、類別與遠端時間|

每張表均有 UUID 主鍵和組織外鍵。資料讀取限定會員的組織及需求版本，Webhook 依部署綁定組織、來源、專案和已連結的 Key。時間戳依 UTC 保存，交期使用日期。風險和逾期天數以查詢當日計算。

遷移先以 `74a83f7e1234` 新增四表和索引，接著 `78bd670f2a43` 補上每工單序號及既有紀錄排序。服務啟動時 `app.seed` 僅補缺失快照。Mock 使用本機資料，Live 等待授權讀取。新增版次保留舊版工單。請勿對使用中的資料庫執行降版刪表。

## 904c4ee12b01 交付與知識資料

新增 18 張表，繼承組織、UUID 主鍵及時間欄位。圖中省略重複的 organizations、users 外鍵。原有需求、FR、AC、Jira 和快照保持原結構。完整索引與唯一鍵見 [Alembic](../backend/migrations/versions/904c4ee12b01_rc_evidence.py)。

```mermaid
erDiagram
    requirements ||--o{ requirement_versions : versions
    requirement_versions ||--o{ functional_requirements : contains
    functional_requirements ||--o{ acceptance_criteria : checks
    requirement_versions ||--o| jira_issues : tracks
    jira_issues ||--o| jira_snapshots : reads
    repositories ||--o{ repository_syncs : history
    repositories ||--o{ development_links : identifies
    requirement_versions ||--o{ development_links : confirms
    repositories ||--o{ test_reports : imports
    requirement_versions ||--o{ test_reports : binds
    requirement_versions ||--o{ test_plans : plans
    test_plans ||--o{ test_cases : groups
    test_cases ||--o{ criterion_cases : covers
    acceptance_criteria ||--o{ criterion_cases : mapped
    test_cases ||--o{ test_executions : runs
    test_reports o|--o{ test_executions : references
    test_executions ||--o{ defects : creates
    test_cases ||--o{ defects : tracks
    requirement_versions ||--o{ acceptance_decisions : signs
    acceptance_decisions ||--o{ project_releases : permits
    requirement_versions ||--o{ project_releases : records
    requirements o|--o{ source_records : converts
    knowledge_documents ||--o{ knowledge_chunks : chunks
    requirement_versions ||--o{ impact_assessments : verifies
    requirements ||--o{ raid_items : tracks
    organizations ||--o| project_policies : thresholds
    requirements ||--o{ demo_scenarios : labels
```

開發關聯以組織、版本、庫、PR、SHA 唯一。AC 與案例透過 criterion_cases 多對多。execution sequence 與 decision ordinal 分別排序，報告依摘要去重。文件按來源、修訂與擁有者識別，舊版 inactive。會議屬私人文件。CI 分支、工作及成品資訊保存在儲存庫 JSON 快照。需求版本對 Jira 沿用原本一版一單。

## 工作區與任務

Alembic 3a7e10398bd2 接續 904c4ee12b01。三個新表均含 organization_id。local_accounts 僅保存密碼雜湊，work_tasks 的 requirement_id 可空。work_task_events 按組織、任務與版本唯一，記錄作者、留言與異動明細。

```mermaid
erDiagram
  members ||--o| local_accounts : "登入"
  members ||--o{ work_tasks : "受派"
  requirements o|--o{ work_tasks : "追蹤"
  work_tasks ||--|{ work_task_events : "版本"
  members ||--o{ work_task_events : "更新"
```

## 背景分析

Alembic 87e45818ebdc 在 3a7e10398bd2 後新增 analysis_jobs。每次分析至多一筆工作，以組織、會員、分析及需求修訂版檢查執行資格。previous_status 保留失敗前狀態。佇列只傳工作 UUID。

```mermaid
erDiagram
  organizations ||--o{ analysis_jobs : "隔離"
  organization_memberships ||--o{ analysis_jobs : "送件"
  ai_analyses ||--o| analysis_jobs : "背景執行"
```


## TPM 增量資料表

```mermaid
erDiagram
    projects ||--o| project_plans : 計畫
    projects o|--o{ work_tasks : 直屬工作
    requirements o|--o{ work_tasks : 需求工作
    organization_memberships o|--o{ project_plans : 負責人
    work_tasks ||--o{ work_dependencies : 後續工作
    work_tasks ||--o{ work_dependencies : 前置工作
    requirement_versions ||--o{ change_choices : 目前版
    requirement_versions ||--o{ change_choices : 比較基準
    requirement_versions ||--o{ acceptance_marks : 驗收版本
    users ||--o{ change_choices : 決策人
    users ||--o{ acceptance_marks : 驗收人
```

`87e45818ebdc → 30d44ce07a18`。四個新增資料表都有 organization_id。計畫內含里程碑清單和樂觀鎖修訂號。工作若有需求，專案從需求取得。前置關係按組織、工作、前置工作唯一。驗收以組織、版本、條件代碼、序號唯一，逐筆追加。退版會影響新資料，既有環境優先前滾修復。

## 交期預估與發布檢查

遷移 `8ea13df409ce` 接續 `7d2b4c3a1e90`。在 `work_tasks` 加入可空的 `forecast_due DATE` 與 `remaining_days INTEGER`，原有資料預設為空。原始截止日仍用 `work_tasks.due`，專案承諾日用 `project_plans.due`。預估變更沿用工作修訂號和 `work_task_events`。

沿用同專案的 `work_dependencies`、里程碑、會員和工作資料。專案發布準備度依核准、Jira 快照、儲存庫、確認關聯、測試、缺陷、簽核及計畫動態計算，沒有另存一份容易過期的可發布旗標。

## 專案決策

Alembic `0265dab31ff8` 接續 `8ea13df409ce`，只新增 `project_decisions` 和索引。組織、專案、提出人與決策人為必要外鍵，結案人可空。每筆保留 2 至 4 個方案、逾期影響、期限、選定索引、理由與結案時間。結案時間空白代表待處理，已結案但選定索引空白代表撤回。以修訂號避免重複決策。應用層沒有刪除或覆蓋決策的入口。

```mermaid
erDiagram
  organizations ||--o{ project_decisions : owns
  projects ||--o{ project_decisions : contains
  organization_memberships ||--o{ project_decisions : requests
  organization_memberships ||--o{ project_decisions : decides
  organization_memberships o|--o{ project_decisions : closes
```

交期重疊與分批試算由目前的工作與證據即時計算，沒有另存發布權限。

## 私人工作區 AI 草稿

`organizations`、`organization_memberships` 各自與 `advice_jobs` 呈一對多。每筆工作有 UUID、組織、會員、類型、狀態、JSON 內容與時間。預覽及待處理階段暫存選定摘要。領取時清空輸入，完成後寫入草稿，失敗時不存模型內容。建立後 15 分鐘停止存取，下次同會員建立預覽才清空過期資料並標為 expired，未再使用前可能仍保存在資料庫中。稽核僅保留類型及用量等資訊。
