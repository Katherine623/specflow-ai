# 技術決策紀錄
|決策|替代方案與優點|代價與限制|選擇理由|
|---|---|---|---|
|模組化單體、REST|微服務可獨立擴縮，GraphQL 適合彈性讀取|單體耦合同一部署，REST 詳情可能傳輸較多資料|一人開發下讓審核、版本、稽核共享交易，較容易重現故障|
|Vue 3、TypeScript、Vite|React 生態廣，Nuxt 適合 SSR|Vue 學習成本與型別維護，SPA 首次需下載 JS|內部管理系統重互動，SFC 整合表單且可漸進載入路由|
|Pinia、Vue Router|元件傳參簡單，手寫 history 相依少|多一層共享狀態，部署需路由 fallback|集中身分、雙語、錯誤與切頁，詳情網址可分享|
|Tailwind CSS、Lucide、ECharts|完整 UI 套件快速，Chart.js 輕巧|需維護自訂樣式與較大圖表資產|統一圖示間距，支援可切換趨勢及圓環、平板重排|
|Python 3.12、FastAPI、Pydantic|Django 管理功能較多，Node 可共用 TS|同步呼叫占用工作執行緒|AI SDK 與資料驗證可重用，Swagger 自動產生|
|SQLAlchemy、Alembic、PostgreSQL|SQLite 易攜，直接 SQL 查詢精細|遷移需審核，ORM 有查詢成本|正式本機展示需交易、列鎖、唯一條件，SQLite 供快速開發及 E2E|
|OpenAI Responses + Structured Outputs、替換式 Provider|自由文字解析簡單，自架模型可控制資料位置|SDK 與模型能力不同，結構正確仍可能語義錯誤|相同 Pydantic 契約驗證兩種 Provider，保留引用與版本|
|Jira v3、先存意圖|直接 POST 開發快，佇列有重送能力|沒有分散式交易，逾時需人工核對|人工確認、唯一版本與標籤查回能降低重複建單|
|Docker Compose、Nginx、Git、GitHub Actions|原生程序便於偵錯，託管服務減少維運|映像下載、鎖檔、首次建置成本|本機可重建、同源 API、支援離線版本控管及未來 CI|
|Ruff、ESLint、Pytest、Vitest、Playwright|人工冒煙測試起步快|瀏覽器測試較慢，合約模擬不代表真實連線|從靜態檢查到瀏覽器覆蓋不同故障，測試庫與展示分離|
