# 系統架構
```mermaid
flowchart LR
  Browser[Vue / Pinia / ECharts] -->|同源 /api| Proxy[Vite 或 Nginx]
  Proxy --> API[FastAPI]
  API --> Guard[會員驗證與租戶權限]
  Guard --> Work[需求版本與審核]
  Work --> DB[(PostgreSQL 16)]
  Work --> AI[AI Provider]
  AI -.明確設定.-> OpenAI[Responses API]
  Work --> Jira[Jira Adapter]
  Jira -.人工確認.-> Cloud[Jira Cloud v3]
  Eval[離線評估] --> AI
```
單一後端分模組部署。瀏覽器透過同源代理，API 文件由 8000 提供。前端依路由切分總覽、需求清單、新增、左右分欄審查、設定。桌面保留側欄，窄螢幕收合。
每次寫入以會員所屬組織查詢，鎖定需求並核對版本。AI 呼叫前提交原文與分析中狀態，回應通過 Schema、引用與驗收覆蓋檢查後寫入獨立版本。Jira 呼叫前提交唯一意圖，使用追蹤標籤回查。外部逾時無自動重送。
開發預設雙 Mock。正式環境停用 Demo 登入及種子，需配置身分及外部服務。未來 AWS 可讓 ALB 轉送到 ECS Fargate，私有子網 RDS 保存資料，S3 私有桶保存附件，CloudWatch 收集去識別日誌與告警，Secrets Manager 透過任務角色注入。此版未建立雲端資源。
