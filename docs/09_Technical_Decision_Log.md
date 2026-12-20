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

## RC 決策、AI 治理與安全

- ADR-09 以人員確認的版本與 SHA 作為證據。PR 候選、CI、Jira、測試簽核各自存放。變更後重算，簽核保留歷史。權責分離若需兩位不同人員，須另加組織政策。
- ADR-10 預設本機檢索和靜態解析。每段 700 字、步長 600，關鍵詞 60%、96 維雙語概念與雜湊向量餘弦 40%。先過租戶、可見性和來源權限，再排序。Python AST、OpenAPI、SQL、Diff 不執行匯入程式。Confirmed、Inferred、Proposed、Unknown 分別對應已有原文、推論、建議及待補。核對結果另存證據摘要。
- ADR-11 外部文件和會議僅作資料。預設本機工具路由，選用模型時只送固定字詞，禁自定任意工具與參數，使用者身分由伺服器決定。知識問答採原文摘錄。原需求分析 Live 仍需資料授權及成本控管。錯誤與低信心結果交由人員處理。
- ADR-12 檢查內容長度，Nginx 限 2 MiB。GitHub 事件上限 1 MiB，使用簽章與摘要去重。報告限 512 KiB、5,000 案例，使用 defusedxml 阻擋 DTD 和實體，不展開壓縮檔，參考 [Python XML 風險](https://docs.python.org/3/library/xml.html)。匯出時防範 [CSV 公式注入](https://owasp.org/www-community/attacks/CSV_Injection)，Excel 關閉自動公式與網址。
- ADR-13 API 單程序以令牌摘要或直接來源、60 秒視窗限制，預設 600 次。結構化紀錄只記方法、路由模板、狀態與耗時。Nginx 和 Uvicorn 停用一般存取日誌。禁止複製金鑰至前端或範例。沒有分散式防濫用、完整 DLP 或企業 SSO，正式對外前須完成安全審查。
