# 本機展示發布計畫
版本 0.1.0。範圍為個人開發工作區的雙 Mock 展示。禁止以展示資料對外承諾 SLA。
1. 保存當前程式與待回退版本、確認資料庫備份可用，檢查 .env 未追蹤。全新 Demo 不需建立 .env。
2. 確認 5173、8000 空閒及 Docker Desktop Linux 引擎可用。執行 docker compose config --quiet 與 README 測試。另查核 migrations/versions 與 SQLAlchemy 對齊。
3. 執行 docker compose up --build -d --wait。一次性 credentials 產生內部密碼，資料庫健康後後端自動遷移、建立缺少的種子並啟動，最後由 Nginx 提供網頁。
4. 確認 docker compose ps、/api/health、/docs，登入 A 後切 B，依 18 腳本核對最新建單 Key 和歷史。credentials 正常退出碼為 0。
5. 記錄映像版本、資料庫目前 revision、測試結果及異常。若無法登入、資料外洩或重複建單，先停止對外使用並依回退計畫處理。
6. 進入企業試點前另行處理企業 UAT、憑證撤銷、網路 TLS、備份演練及 Live 測試專案授權。推送後至 [GitHub Actions](https://github.com/Katherine623/specflow-ai/actions) 核對該次提交的 CI 結果。

## Sprint 7–8 發布檢查

先備份並核對 231ddc2df260 的既有關聯。以 [README](../README.md) 的 Compose 流程原地升級，核對 head 為 78bd670f2a43。查詢已建單資料與快照對應、試用欄位與側欄、重整查看背景讀取、檢查同步不更動審核。預設維持本機回環與 Mock。Live 另走[沙箱程序](21_Jira_Delivery.md)。

## RC 發行與 RACI

本機候選版 1.0.0-rc.1，資料庫 head 為 904c4ee12b01。先備份與隔離還原，檢查遷移差異、測試和版本，再依 [指南](V1_COMPLETE_GUIDE.md) 啟動。核對 /api/health、/openapi.json 與受控示範資料。正式部署需核准的沙箱證據、資安檢查、營運負責人及業務簽核。尚未發行 Git tag、推送或上雲。

|工作|執行 R|負責 A|諮詢 C|知會 I|
|---|---|---|---|---|
|需求基準與驗收條件|BA|PM|工程、客戶|QA|
|提交關聯及 CI|工程師|工程主管|PM|QA|
|SIT、複測及證據|QA|測試主管|工程|PM|
|UAT 決策|授權代表|業務主管|QA、PM|工程|
|Live 權限|平台管理員|資安主管|資料擁有者|PM|
|部署及回復|維運|發行負責人|資安、DBA|使用部門|

表列為建議角色分工。系統實際簽核仍限 PM、Admin。
