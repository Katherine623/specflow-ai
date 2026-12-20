# SpecFlow AI 開發進度
## Sprint 0 · 規格與架構
已檢查空白工作區，建立獨立 Git 目錄及保存規格。Windows / Python 3.12.6 / Node 22.19 / Docker Desktop。外部 API 與企業 UAT 待驗證。
完成架構、頁面規劃與 ERD。實測原檔及 SPEC SHA-256 一致，Docker 引擎可用。尚無可執行服務，下一步建置遷移與身分權限。

## Sprint 1 · 平台與權限
- 已完成｜登入、兩租戶四角色、Admin 管理、19 表遷移
- 實測｜Alembic upgrade / check 與 2 項 pytest 通過，已修正 Windows 暫存檔鎖定
- 未完與已知問題｜Starlette 測試用戶端有相依套件棄用提示。正式身分整合待驗證
- 下一步｜需求 CRUD、版本及指標

## Sprint 2 · 需求與儀表板 API
- 已完成｜草稿、快照、篩選排序、回饋、7 KPI 與圖表資料
- 實測｜3 項 pytest 通過，包含資料庫總數比對與跨租戶 404
- 未完與已知問題｜畫面與 PostgreSQL 實測待後續整合；大量資料時需精簡統計查詢
- 下一步｜建立分析 Schema 與 Mock / OpenAI

## Sprint 3 · AI 分析
- 已完成｜12 個區塊、5 案例、版本化提示詞、Responses API、原文引用、重新分析
- 實測｜9 項 pytest 通過，含五案例、失敗保留、封鎖核准、版本與原始輸出
- 未完與已知問題｜Mock 是規則樣板，無真實模型品質證據。OpenAI 線上待驗證
- 下一步｜人工審核與 Jira 對帳

## Sprint 4 · 審核與 Jira
- 已完成｜審核、修改失效、版本、預覽、明確確認、唯一意圖、稽核及對帳
- 實測｜14 項 pytest 通過，涵蓋五種 Jira Mock 情境
- 未完與已知問題｜Live 僅按官方文件實作，企業專案自訂欄位、權限及真實寫入待驗證
- 下一步｜整合前端與資料庫，執行評估及 E2E

## Sprint 5 · 品質評估與端對端驗收
- 已完成｜完成主畫面、雙語、設定、30 筆標準案例、CSV 匯出與隔離測試
- 實測｜SQLite pytest 19 項，初次 PostgreSQL 14 項，Vitest 4 項，Chromium 8 組（20 AC 與五案例），Ruff、ESLint、建置通過。Mock 評估 30 筆
- 未完與已知問題｜Live 僅用本機 SDK transport 與 metadata fixture。人工評分與 UAT 未執行
- 下一步｜Compose 整套驗證、文件、回歸及版面確認

## Sprint 6 · 本機展示與交付
- 已完成｜20 份 PM 文件、英文示範稿、繁中字型、桌機平板檢查、Docker 完整串接、Mock v2 五案例驗收情境、CI 定義
- 實測｜兩次 Docker Compose 建置與啟動、Swagger 200、代理健康檢查、Docker UI 建立 MOCK-0154-4 並在 PostgreSQL 核對僅一次嘗試。兩組織各 7 KPI 逐一對 SQL 一致。v2 SQLite / PostgreSQL 各 19 項 pytest、Vitest 4、Chromium 8 組含 20 AC、30 筆 Mock 評估均完成。兩種資料庫 Alembic check、Ruff、ESLint、vue-tsc 與 Vite 皆通過。獨立 production 設定檢查 Demo 403、Admin 登入、角色調整、Provider 缺金鑰回退與 Jira 停用
- 未完與已知問題｜未執行付費 OpenAI、真實 Jira、企業 UAT、GitHub Actions 遠端、AWS、復原演練與真人效益評估。部分前端套件與後端 TestClient 有棄用警告；未實作完整金鑰輪替或企業 SSO。示範資料保留舊版模型結果，新增分析使用 mock-rules-v2
- 下一步｜取得實際企業授權後進行測試專案驗證與人工評估。後續更新棄用依賴及加強身分與營運控制
