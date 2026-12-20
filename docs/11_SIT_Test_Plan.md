# 系統整合測試
## 環境與隔離
本機 Windows、Python 3.12、Node 22、Docker Desktop、PostgreSQL 16 與 Chromium。pytest 預設新建 SQLite 暫存資料庫，TEST_DATABASE_URL 僅指向專用測試庫。Playwright 使用 5174、8010 和獨立暫存 DB。所有 Provider 都用 Mock 或本機回應。命令見 README。
## 測試層次
|區域|輸入或故障|通過準則|
|---|---|---|
|ORM 與 Alembic|空庫升版、再次 check、UUID 關聯|無模型漂移，版本與 Jira 唯一|
|權限|兩組織、四角色、不同 token|Viewer 修改 403，跨租戶資源 404|
|AI|五組補答、假引用、模擬失敗|原文可重讀、錯誤不進審核、必要問題阻擋|
|Jira|無權、逾時、遺失回應、本地提交故障|不得重送，找到唯一標籤後復原|
|前端|輸入空白、身分、切換語言、重新整理|雙語狀態、必填限制、資料保留|
|端對端|參照 13 追溯矩陣|20 項 AC 在 Mock 跑通|
## 執行紀錄
SQLite 與 PostgreSQL 各 19 項 pytest、4 項 Vitest、8 組 Playwright 通過。30 筆 Mock 評估可產生 CSV。Docker 前端經 Nginx 到 PostgreSQL 完成建單並重整，確認單次嘗試。線上企業連線、真實模型及真人驗收待驗證。測試失敗應保留 Playwright trace 或 pytest 斷言、登錄缺陷、修正後重跑原案例。

## 補充本地檢查
以 Docker PostgreSQL 的獨立 SQL 聚合核對 A、B 兩組織各七個 KPI 與分布總和。小時與百分比容許畫面四捨五入差異，兩組皆通過。另以暫存資料庫設定 APP_ENV=production 且 DEMO_LOGIN=true，驗證 accounts 為空、demo-login 為 403，Admin 初始登入、加入 Viewer 再改 PM、停用 Jira 及無金鑰回到 Mock 皆如預期。此為本機設定測試，企業部署仍待驗證。
