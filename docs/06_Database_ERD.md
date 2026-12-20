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
