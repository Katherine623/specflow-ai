# 系統架構

## 目前的交付架構 · 480b5ae

前端以工作總覽、需求管理與專案追蹤為主要入口。後端以組織和角色限制讀寫，將需求版本、程式提交、測試與簽核證據分開保存。GitHub 讀取和 Jira 狀態同步不會代替人工驗收。

```mermaid
flowchart LR
    UI["Vue 3"] --> API["FastAPI · 租戶與角色檢查"]
    API --> Req["需求版本與人工審核"]
    API --> Hub["整合中心"]
    Req --> AI["規則或已設定的模型"]
    Req -->|另行確認建單| Jira["Jira Cloud"]
    Jira -->|狀態| Hub
    GH["GitHub PR 與 CI"] --> Hub
    SF["Salesforce 與 Confluence"] --> Hub
    Hub --> DB[(PostgreSQL)]
    Req --> DB
    DB --> Gate["核對版本、缺陷、SIT 與 UAT"]
    Gate --> Decision["發布或暫緩"]
```

圖示為可設定的資料流。實際連線範圍見[實測證據](Portfolio_Evidence.md)。本機 Compose 使用 PostgreSQL，隔離開發可使用 SQLite。AWS 採用[無伺服器架構](27_AWS_Serverless.md)。下列早期架構與試點規劃保留作為版本歷史。

## 初版需求與審核流程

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

## RC 系統與整合架構

```mermaid
flowchart LR
  Browser[Vue 3 · Pinia · ECharts] --> Proxy[Nginx]
  Proxy --> API[FastAPI · RBAC · 頻率限制]
  API --> Analysis[需求版本與 AI 審查]
  API --> Evidence[GitHub · CI · RTM · 品質]
  API --> Knowledge[文件權限 · 靜態解析 · 混合檢索]
  API --> Insights[RAID · Copilot · 報告]
  Insights --> Evidence
  Insights --> Knowledge
  Analysis --> DB[(PostgreSQL 16)]
  Knowledge --> DB
  Evidence --> DB
  DB -. 選用 .-> Vector[pgvector]
  API --> Adapters[唯讀 Adapter]
  Worker[單程序排程] --> Adapters
  Adapters --> Mock[本機模擬]
  Adapters -. 授權 .-> External[GitHub · Jira · Salesforce · Graph · Confluence]
  External -. GitHub 與 Jira 事件 .-> Verify[簽章 · 去重 · 重新讀取]
  Verify --> Worker
  Analysis -. 獨立人工確認 .-> Jira[Jira 建單與對帳]
```

## 交付與資料流

```mermaid
flowchart TD
  S[CRM 案件或私人會議] --> H{本人確認分享}
  H --> Q[需求原文與版本]
  Q --> A[分析與人工釐清]
  Q --> K[授權檢索與變更差異]
  A --> P[PM 核准並確認建單]
  P --> J[Jira 唯讀快照]
  J --> C[候選 PR 或手動指定]
  C --> V{確認版本與 SHA}
  V --> T[動態 RTM]
  A --> AC[FR 與驗收條件]
  AC --> D[確認正式案例]
  D --> E[測試執行]
  E --> F[失敗建立缺陷]
  F --> R[修正後複測]
  R --> E
  E --> T
  CI[受管理 CI 與報告] --> T
  T --> U[人工 SIT 再 UAT]
  U --> L[重新計算發版條件]
  L --> M[本機發版紀錄與報表]
```

瀏覽器只持有會員工作階段。API 先驗會員與組織，再以範圍查詢讀取資料。GitHub Webhook 不直接寫入狀態，排程重讀避免舊事件覆蓋。測試及簽核以版本和證據摘要綁定。RTM 批次查詢後分組，報表由同一矩陣核算。大量資料仍需分頁與讀取模型。詳見 [整合設計](V1_INTEGRATION_STATUS.md)。

## 私用試點

[單機部署套件](26_AWS_Pilot.md)將 Vue 靜態資產和 FastAPI 封裝為單一映像。PostgreSQL 使用獨立資料卷，沒有對外連接埠。預設關閉自助註冊、示範登入及外部背景整合。此設計仍有單機故障風險。

```mermaid
flowchart LR
  Browser[管理者瀏覽器] --> Tunnel[本機 SSH 通道]
  Tunnel -->|限指定 IPv4 的 TCP 22| Host[私用 Linux 主機]
  Host -->|127.0.0.1 連接埠 18080| Web[Vue 與 FastAPI]
  Web -->|Docker 內部網路| DB[(PostgreSQL 16)]
```

## 無伺服器試點

[架構圖、權限與資料流](27_AWS_Serverless.md)記錄四個 Lambda 入口、私有 Aurora PostgreSQL、SQS 及 EventBridge Scheduler。入口可公開開啟登入頁，工作區仍由擁有者登入、會員角色和租戶權限保護。


## TPM 工作區與私用示範

```mermaid
flowchart TD
    T[使用者] --> C[CloudFront 公開入口]
    C --> S[私有 S3 與 Vue]
    C --> G[HTTP API Gateway]
    G --> F[FastAPI Lambda 驗證來源與會員]
    F --> B[工作摘要與週報]
    F --> D[計畫、變更、驗收]
    F --> Q[SQS 僅傳工作識別碼]
    Q --> A[分析 Lambda]
    A --> P[(私有 Aurora PostgreSQL)]
    B --> P
    D --> P
    M[遷移 Lambda 與 Alembic] --> P
    L[本機 Vue 與 FastAPI] --> X[(本機 PostgreSQL)]
```

彙整採用批次查詢，先依組織限制資料，再將驗收條件按需求去重。任務相依修改與狀態切換對組織列加鎖。變更及驗收寫入檢查需求與版本，衝突回 409。既有 Jira 同步與 GitHub 只讀整合保留，示範站排程關閉。完整雲端限制見 [AWS 操作](27_AWS_Serverless.md)。

## 私人站 Bedrock 工作流程

使用者開啟功能 → 工作區 API 依角色與組織整理事實 → 顯示預覽 → 使用者確認 → SQS 傳送工作識別碼 → 分析 Lambda 再核對會員與開關，先提交領取狀態 → 專用推論 Lambda 呼叫東京區 Nova Lite → 驗證輸出 → 原會員查看草稿。重複訊息不會重新執行已領取的工作。來源紀錄、期限計算、版本比對與核准維持由應用程式處理。
