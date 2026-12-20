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
  requirements ||--o{ integration_events : records
  requirements o|--o{ audit_logs : traces
  requirements ||--o{ user_feedback : receives
  users ||--o{ approval_records : signs
  users ||--o{ user_feedback : comments
```
UUID 主鍵與 UTC 時戳共用。全域使用者透過唯一的組織會員關聯取得角色，業務表均含 organization_id。需求顯示編號限租戶唯一。版本以需求與序號唯一，保存輸入快照和人工結果，ai_analyses 保存獨立原始輸出。每版本最多一筆 Jira 意圖，重試與對帳事件另存。FR 代碼在版本內唯一，驗收條件以外鍵連回 FR。
