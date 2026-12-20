# Sprint 7–8 修改檔案清單

以工作區原始版本 `aa87926` 為基準，修改 30 個檔案，新增 22 個，共 52 個。清單包含本文件。未納入密鑰、資料庫、測試暫存或建置產物。

## 專案設定與狀態

README、環境設定範例和進度。

|狀態|相對路徑|
|---|---|
|修改|[.env.example](../.env.example)|
|修改|[DEVELOPMENT_STATUS.md](../DEVELOPMENT_STATUS.md)|
|修改|[README.md](../README.md)|

## 後端與資料庫

唯讀 Jira 用戶端、簽章驗證、同步排程、租戶查詢、資料表及測試。

|狀態|相對路徑|
|---|---|
|修改|[backend/app/db.py](../backend/app/db.py)|
|新增|[backend/app/delivery_query.py](../backend/app/delivery_query.py)|
|新增|[backend/app/delivery.py](../backend/app/delivery.py)|
|新增|[backend/app/jira_client.py](../backend/app/jira_client.py)|
|新增|[backend/app/jira_events.py](../backend/app/jira_events.py)|
|新增|[backend/app/jira_probe.py](../backend/app/jira_probe.py)|
|新增|[backend/app/jira_read.py](../backend/app/jira_read.py)|
|修改|[backend/app/jira.py](../backend/app/jira.py)|
|修改|[backend/app/main.py](../backend/app/main.py)|
|修改|[backend/app/requests.py](../backend/app/requests.py)|
|修改|[backend/app/seed.py](../backend/app/seed.py)|
|新增|[backend/app/sync.py](../backend/app/sync.py)|
|新增|[backend/migrations/versions/74a83f7e1234_jira_delivery.py](../backend/migrations/versions/74a83f7e1234_jira_delivery.py)|
|新增|[backend/migrations/versions/78bd670f2a43_sync_order.py](../backend/migrations/versions/78bd670f2a43_sync_order.py)|
|修改|[backend/test_server.py](../backend/test_server.py)|
|修改|[backend/tests/conftest.py](../backend/tests/conftest.py)|
|新增|[backend/tests/test_delivery.py](../backend/tests/test_delivery.py)|

## 前端

交付清單、側欄、工單與五分頁、雙語、版面及瀏覽器測試。

|狀態|相對路徑|
|---|---|
|新增|[frontend/e2e/delivery.spec.ts](../frontend/e2e/delivery.spec.ts)|
|修改|[frontend/package-lock.json](../frontend/package-lock.json)|
|修改|[frontend/package.json](../frontend/package.json)|
|新增|[frontend/src/ActivityTimeline.vue](../frontend/src/ActivityTimeline.vue)|
|修改|[frontend/src/Dashboard.vue](../frontend/src/Dashboard.vue)|
|新增|[frontend/src/delivery.css](../frontend/src/delivery.css)|
|新增|[frontend/src/delivery.test.ts](../frontend/src/delivery.test.ts)|
|新增|[frontend/src/delivery.ts](../frontend/src/delivery.ts)|
|新增|[frontend/src/DeliveryGrid.vue](../frontend/src/DeliveryGrid.vue)|
|新增|[frontend/src/DeliveryPanel.vue](../frontend/src/DeliveryPanel.vue)|
|修改|[frontend/src/main.ts](../frontend/src/main.ts)|
|新增|[frontend/src/ProgressPill.vue](../frontend/src/ProgressPill.vue)|
|修改|[frontend/src/Review.vue](../frontend/src/Review.vue)|
|修改|[frontend/src/store.ts](../frontend/src/store.ts)|

## 文件與畫面

規格、追溯、測試、操作方式及展示畫面。

|狀態|相對路徑|
|---|---|
|修改|[docs/01_Product_Requirements_Document.md](../docs/01_Product_Requirements_Document.md)|
|修改|[docs/02_Product_Roadmap.md](../docs/02_Product_Roadmap.md)|
|修改|[docs/03_User_Stories.md](../docs/03_User_Stories.md)|
|修改|[docs/04_Acceptance_Criteria.md](../docs/04_Acceptance_Criteria.md)|
|修改|[docs/05_System_Architecture.md](../docs/05_System_Architecture.md)|
|修改|[docs/06_Database_ERD.md](../docs/06_Database_ERD.md)|
|修改|[docs/07_API_Specification.md](../docs/07_API_Specification.md)|
|修改|[docs/11_SIT_Test_Plan.md](../docs/11_SIT_Test_Plan.md)|
|修改|[docs/12_UAT_Test_Plan.md](../docs/12_UAT_Test_Plan.md)|
|修改|[docs/13_Requirements_Traceability_Matrix.md](../docs/13_Requirements_Traceability_Matrix.md)|
|修改|[docs/14_Release_Plan.md](../docs/14_Release_Plan.md)|
|修改|[docs/15_Rollback_Plan.md](../docs/15_Rollback_Plan.md)|
|修改|[docs/17_User_Manual.md](../docs/17_User_Manual.md)|
|修改|[docs/20_Project_Backlog.md](../docs/20_Project_Backlog.md)|
|新增|[docs/21_Jira_Delivery.md](../docs/21_Jira_Delivery.md)|
|新增|[docs/22_Sprint_7_8_Changes.md](../docs/22_Sprint_7_8_Changes.md)|
|新增|[docs/screenshots/delivery-mobile.png](../docs/screenshots/delivery-mobile.png)|
|新增|[docs/screenshots/delivery.png](../docs/screenshots/delivery.png)|

## 交付界線

- [SIT 證據](11_SIT_Test_Plan.md) 和 [RTM](13_Requirements_Traceability_Matrix.md) 記載本機驗證。[UAT](12_UAT_Test_Plan.md) 留待企業實際簽核。
- [操作手冊](17_User_Manual.md) 說明六項篩選、十個情境與風險計算。[沙箱驗證](21_Jira_Delivery.md) 說明啟用條件和授權範圍。
- 建議下一階段優先核對 Jira 站點的工作流程和欄位權限，再安排受控 Webhook 試點、監控與資料保留測試。
