# SpecFlow AI 作品實測證據

2026-12-21 台灣時間。所有畫面均為獨立示範公司，無客戶實績。此頁說明本輪可再現的檢查與限制。

## 可展示成果

- [桌機工作總覽](screenshots/tpm-aws-home.png)使用資料庫內的需求及兩個有前後關係的工作，顯示工作負責人和專案負責人。
- [變更評估](screenshots/tpm-aws-change.png)顯示客戶原文、七天補充條件、相關工作及尚無 GitHub 關聯的狀態。
- [手機專案追蹤](screenshots/tpm-aws-project-mobile.png)可查看專案計畫、開發分母、驗收與下一步。
- [雙語週報 PDF](screenshots/tpm-weekly.pdf)由正式發布的示範站生成草稿，再由 Chromium 列印。週報保留使用者輸入的原文和證據時間。
- [三分鐘中英文展示腳本](Three_Minute_Demo.md)供排練。

## 自動化結果

| 項目 | 實測結果 |
|---|---|
| pytest | 2026-12-23 SQLite 270 項通過，隔離 PostgreSQL 16 重跑同一套 270 項通過；基礎設施測試 12 項及真實 Lambda 套件整合腳本通過 |
| 資料庫升級 | Alembic upgrade、check 通過，舊環境前後保留 168 筆需求、344 筆版本、50 筆工單、97 筆核准 |
| 前端 | 2026-12-23 Vitest 48 項、Playwright Chromium 33 項通過。Ruff、格式、ESLint、TypeScript 與 Vite 建置通過 |
| 瀏覽器檢查 | 29 個已登入頁面 × 1440×900、1280×720、768×1024、390×844。116 次檢查未偵測到空白頁、文件超寬、空連結或主控台錯誤，另抽看主要頁面截圖 |
| 雲端實測 | CloudFormation、Lambda、SQS、Aurora PostgreSQL 17.9、S3、CloudFront、API Gateway。兩個獨立瀏覽器工作階段讀回同一筆示範需求。第二個示範組織提交分析，收到 202 並更新版本 |
| 存取限制 | CloudFront 提供公開登入入口，未登入只回傳 owner-lock 狀態；工作區資料仍由擁有者 Cookie、會員角色和租戶隔離保護。匿名 S3 與直接 API 實測回 403，跨租戶查詢回 404 |

本機重跑請依 README 的環境說明，後端執行 `python -m pytest -q`、`ruff check .`、`ruff format --check .`。前端執行 `npm test`、`npm run lint`、`npm run build`、`npm run e2e`。資料庫驗證請使用隔離測試庫，勿將測試連到示範站。打包與 ZIP 測試見 [AWS 文件](27_AWS_Serverless.md)。

## 使用者路徑

以 AWS 已登入且已載入案例的首頁作為起點，使用 Chromium 逐一點擊並驗證目標畫面。已逾期篩選 1 次，開啟變更分析 2 次，專案內展開驗收清單 3 次，週報預覽 1 次。此處僅計到達操作入口，填寫、確認及實際簽核另計。首次載入一次約 19.5 秒，隨後一次約 1.8 秒，包含瀏覽器與網路時間。CPU、快取及資料庫暫停狀態都會影響，無服務等級保證。

## 適合寫入履歷的客觀敘述

以 Vue 3、FastAPI 和 PostgreSQL 完成多租戶技術專案管理工作區，支援人工核准、需求變更決策、工作相依與逐條驗收。部署至 AWS 無伺服器私用環境。在 SQLite 與 PostgreSQL 跑過同一套 63 項後端測試，另完成 20 項瀏覽器案例與 4 種尺寸檢查。

## 尚待驗證

未執行正式 Jira、GitHub 或 OpenAI 串接，案例採 Mock、規則與資料庫查詢。未演練備份還原、真實換 IP、長期成本、壓力與企業資安驗收。外部網路實機未測，拒絕 IP 以 CloudFront 函數事件測試。未做真人五秒理解測試、真人三分鐘全流程計時或逐一人工驗證所有按鍵和瀏覽器。不可據此推論節省工時、準確率、商業效益或企業採用。
