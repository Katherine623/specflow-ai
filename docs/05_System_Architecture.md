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
每次寫入以會員所屬組織查詢，鎖定需求並核對版本。AI 呼叫前提交原文與分析中狀態，回應通過 Schema、引用與驗收覆蓋檢查後寫入獨立版本。Jira 呼叫前提交唯一意圖，使用追蹤標籤回查。建單逾時無自動重送。
開發預設雙 Mock。正式環境停用 Demo 登入及種子，需配置身分及外部服務。未來 AWS 可讓 ALB 轉送到 ECS Fargate，私有子網 RDS 保存資料，S3 私有桶保存附件，CloudWatch 收集去識別日誌與告警，Secrets Manager 透過任務角色注入。此版未建立雲端資源。

## Sprint 7–8 交付資料流

```mermaid
flowchart LR
  UI[需求清單與詳情] -->|查詢| Read[依組織與版本查詢]
  Read --> DB[(PostgreSQL)]
  UI -->|PM 或 Admin| Manual[手動同步與進度對帳]
  Hook[Jira 更新通知] --> Gate[原始位元組驗簽與租戶比對]
  Gate -->|去重與時序檢查| Queue[(事件紀錄)]
  Queue --> Worker[FastAPI 背景工作]
  DB -->|到期及重試時間| Worker
  Manual --> Lock[鎖定同租戶工單]
  Worker --> Lock
  Lock --> Mock[本機情境]
  Lock -->|僅 GET| Jira[Jira Cloud v3]
  Mock --> Apply[比較遠端時間及欄位]
  Jira --> Apply
  Apply -->|交易寫入快照、歷史、同步結果| DB
  Approval[核准與人工確認] --> Creation[既有建單及結果對帳]
  Creation -->|成功後初始化快照| DB
```

- 進度模組只處理已成功建單的版本。背景工作的候選清單每 5 秒掃描一次，每批最多 25 筆，依資料庫到期時間安排。PostgreSQL 以工單列鎖序列化寫入，背景遇鎖跳過，取得鎖後重新讀取快照。個別失敗獨立提交，重啟後繼續處理。
- 已簽章的 Live 事件僅通知系統回讀。數筆待處理事件可共用一次 GET，快照只代表實際讀到的狀態。兩次讀取之間的所有 Jira 變更未必都能還原。Mock 可在本機直接模擬事件及狀態改變。
- 清單透過 SQL 視窗函數按需求選最新建單版本，關聯快照後才統計、篩選和分頁。清單與詳情均讀本機資料，不因開啟清單而逐列請求 Jira。
- 同步不修改需求、分析版本、人工核准或 UAT。讀取失敗沿用最後成功資料。建單結果不明仍須走原本建單對帳。部署和外部限制見[沙箱驗證](21_Jira_Delivery.md)。
