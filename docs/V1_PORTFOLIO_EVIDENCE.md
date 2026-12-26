# 作品集案例與可查證成果

> 歷史紀錄 · 2026-12-20 · 1.0.0-rc.1。下文的版本、測試與連線狀態以當時環境為準。現況見[作品實測證據](Portfolio_Evidence.md)。

## 問題及設計

需求獲得核准後，PM 仍須回答工程改了哪一版、測試覆蓋了什麼，以及誰確認能交付。以「七天代理主管」案例串聯來源衝突、變更範圍、開發提交、CI、缺陷複測及驗收。示範的核心決策是拒絕讓單一狀態替代整條證據。

|層級|可證明的內容|入口|
|---|---|---|
|已實作|沿用 Vue 3、TypeScript、FastAPI、SQLAlchemy、PostgreSQL，新設 18 張表、版本關聯、混合檢索、測試與驗收、風險、報告|[架構](05_System_Architecture.md) · [ERD](06_Database_ERD.md) · [API](07_API_Specification.md)|
|已通過本機測試|同一套 48 項後端測試分別在 SQLite 與 PostgreSQL 通過，向量環境重跑其中 18 項。Vitest 12 項、Chromium 15 項，另有本機還原演練與 IaC 靜態檢查|[測試報告](V1_TEST_REPORT.md)|
|已通過真實服務驗證|本機實際執行 PostgreSQL 16、pgvector、Docker、Nginx 與 Chromium。外部企業 SaaS 和雲端沒有已通過項目。|[驗證範圍](V1_INTEGRATION_STATUS.md)|
|僅使用 Mock／替身|GitHub、Actions、Jira、Salesforce、Confluence、Teams、模型工具選擇。100 筆合成任務離線評估只用於規則引擎的回歸檢查，不用規則的對照基準在其中三項同樣滿分。|[逐筆評估](../backend/evaluation/rc_results.json)|
|尚未完成|真實服務沙箱、企業身分與完整 ACL、權杖自動輪替、跨服務壓測、完整資安與無障礙覆核、真人簽收、正式環境部署|[後續](20_Project_Backlog.md)|

## 可用於履歷的表述

- 在既有 Vue 3 與 FastAPI 專案實作版本化需求管理，串聯 Jira 快照、GitHub PR／SHA、CI、測試執行、缺陷複測和 SIT／UAT 簽核，支援追溯缺口及報表匯出。
- 以 SQLAlchemy、Alembic 增量擴充 18 張組織隔離資料表，驗證 SQLite、PostgreSQL 16 及可選 pgvector 查詢，完成本機備份還原與四表主鍵比對。
- 建立外部服務唯讀 Adapter、Mock 與契約測試，使用 pytest、Vitest、Playwright 驗證 RBAC、跨租戶拒絕、事件去重及端到端交付流程。
- 建立離線評估工具與 100 筆合成標註，作為規則引擎改版時的回歸檢查。標註與規則同源，分數只代表前後版本是否一致，不作為 AI 分析品質的證據。

[操作展示](V1_COMPLETE_GUIDE.md) · [英文講稿](18_Demo_Script.md)。以上限定為本機作品成果。沒有客戶導入、營收、真實用戶、節省工時、延期預測準確率或成本效益證據。
