# 系統整合測試
## 環境與隔離
本機 Windows、Python 3.12、Node 22、Docker Desktop、PostgreSQL 16 與 Chromium。pytest 預設新建 SQLite 暫存資料庫，TEST_DATABASE_URL 僅指向專用測試庫。Playwright 使用 5174、8010 和獨立暫存 DB。這組自動化回歸測試使用模擬或本機回應。獨立沙箱的 Jira、GitHub App 與模型實測另列於[作品實測證據](Portfolio_Evidence.md)，不以 CI 通過推定外部整合已驗收。命令見[測試報告](V1_TEST_REPORT.md)。
## 測試層次
|區域|輸入或故障|通過準則|
|---|---|---|
|ORM 與 Alembic|空庫升版、再次 check、UUID 關聯|無模型漂移，版本與 Jira 唯一|
|權限|兩組織、四角色、不同 token|Viewer 修改 403，跨租戶資源 404|
|AI|五組補答、假引用、模擬失敗|原文可重讀、錯誤不進審核、必要問題阻擋|
|Jira|無權、逾時、遺失回應、本地提交故障|不得重送，找到唯一標籤後復原|
|前端|輸入空白、身分、切換語言、重新整理|雙語狀態、必填限制、資料保留|
|端對端|參照 13 追溯矩陣|原 20 項 AC 與新增介面案例於 Mock 跑通|
## Sprint 6 執行紀錄
SQLite 與 PostgreSQL 各 19 項 pytest、4 項 Vitest、8 組 Playwright 通過。30 筆 Mock 評估可產生 CSV。Docker 前端經 Nginx 到 PostgreSQL 完成建單並重整，確認單次嘗試。線上企業連線、真實模型及真人驗收待驗證。測試失敗應保留 Playwright trace 或 pytest 斷言、登錄缺陷、修正後重跑原案例。

## 補充本地檢查
以 Docker PostgreSQL 的獨立 SQL 聚合核對 A、B 兩組織各七個 KPI 與分布總和。小時與百分比容許畫面四捨五入差異，兩組皆通過。另以暫存資料庫設定 APP_ENV=production 且 DEMO_LOGIN=true，驗證 accounts 為空、demo-login 為 403，Admin 初始登入、加入 Viewer 再改 PM、停用 Jira 及無金鑰回到 Mock 皆如預期。此為本機設定測試，企業部署仍待驗證。

## Sprint 7–8 驗證紀錄 · 2026-12-20

|項目|修改前 aa87926|交付版 0.2.0|驗證重點|
|---|---|---|---|
|pytest 暫存 SQLite|19|30 通過|新增 11 項交付測試|
|pytest PostgreSQL 16 專用測試庫|19|30 通過|保留原庫，專用資料庫驗證遷移與交易|
|Vitest|4|8 通過|雙語、欄位偏好、時間軸、權限與 UAT 提示|
|Playwright Chromium|8 組|11 組通過|原始案例及新交付流程，涵蓋桌機與平板|
|靜態檢查及建置|本次另驗|通過|Ruff check、Ruff format、ESLint、vue-tsc --noEmit、Vite production build|
|Docker 與資料庫|231ddc2df260|78bd670f2a43|Compose config、建置啟動、Alembic check、Nginx 健康檢查與 Mock 連線檢查|

- 升級前備份。升級後對原展示庫比對整表內容摘要及筆數，162 筆需求、338 個版本、49 張工單、96 筆核准紀錄一致。保留 credentials 和 pgdata。初始化 49 份 Mock 快照，資料庫另觀察到 49 筆 scheduled 讀取。實查 1366 與 390 像素清單及 820 像素側欄。
- [交付測試](../backend/tests/test_delivery.py) 覆蓋快照十項資訊、角色與租戶、組織停用、多版本、UTC 轉換、到期排程、異常恢復、簽章重送、亂序、防止資料倒退、限流及對帳。每頁 1 和 100 筆的 SQL 次數相同，含身分驗證不多於五次。
- 本機攔截驗證 Live 流程只有 GET。通知中的 Done 未覆蓋實際回讀的 Testing。遇到 429 且有 Retry-After 時保留資料與待恢復記錄，無有效秒數時等下次週期。真實 Jira、Webhooks 網路傳遞及企業 UAT 待授權驗證。
- 曾遇到 Docker 時鐘回退造成紀錄排序錯誤，改以每工單序號排序並加入回歸。Playwright 編輯步驟曾在重新分析完成前操作，改為等待實際狀態再編輯。修正後整套重跑。Starlette TestClient 使用 httpx 仍有棄用提醒，後續需追蹤相依套件更新。
- [RTM](13_Requirements_Traceability_Matrix.md) 記錄每項本機測試依據。[真人驗收](12_UAT_Test_Plan.md) 獨立執行。

## RC 整合測試

1. 從 b33692a 建立基線。比對乾淨安裝和既有 PostgreSQL 升級，另測 SQLite 及啟用 vector 的 PostgreSQL。每次使用獨立測試庫。
2. 依 [TC-035 至 TC-046](13_Requirements_Traceability_Matrix.md) 檢查未授權讀寫、跨租戶 ID、版本衝突與否決流程。GitHub 錯誤須保留最後快照，簽章失敗不入列。XML 外部實體與不合法報告應拒絕。
3. 以七天案例跑失敗、修正、確認新 SHA、複測及兩次人工簽核。驗證 Done 後仍需補件、舊版矩陣無新工單、跨頁下鑽、空分母、CSV、Excel 及列印輸出。
4. 將服務回應用 MockTransport 或替身攔截，另核對文件權限、CRM 去重、會議草稿、Copilot 工具、RAID 與報告。實際結果、警告與未驗項目見 [測試報告](V1_TEST_REPORT.md)。

## TC-050、051 無伺服器試點

先依[本機驗證](27_AWS_Serverless.md)打包。執行 test_serverless.py，核對兩次遷移、受限帳號、未授權請求、分析工作重送及排程。後端 pytest 再強制佇列傳輸錯誤、角色撤回與版本過期，檢查沒有重複版本或跨企業資料。另須獲授權在 AWS 驗證實際網路、IAM、TLS、排程、冷啟動與還原。


## TPM 整合回歸

1. 空白資料庫升至 30d44ce07a18 並執行 Alembic check，再從舊環境升級核對需求、版本、工單及核准筆數。
2. 建立 A、B 租戶，以跨組織 ID 查詢、修改及存取驗收紀錄。應回 404。Viewer 和 Engineer 不可儲存決策、計畫或驗收。過期 revision、ordinal 應回 409。
3. 先建立 A → B 的前置關係，再嘗試 B → A，應拒絕。前置未完成時不可完成後續工作。比較逾期清單及實際工作。
4. 送出七天代理補充，檢查預覽不改資料、保存後保留原版、改版須重審。無 GitHub 關聯須顯示未知。Jira 重複事件、逾時、失敗及復原沿用既有案例。
5. 模擬 Jira Done，確認未簽 UAT。逐條未通過需理由，通過需證據。簽核後修改驗收狀態應觸發複驗。
6. 兩個獨立瀏覽器工作階段載入同一示範，核對需求一致。覆核週報日期、時區、專案、雙語、編輯及 PDF。直接請求 API 與私有儲存桶應拒絕。

實作見 test_tpm.py、test_briefing.py、tpm.spec.ts 與 focus.spec.ts。[實測與待驗](Portfolio_Evidence.md)。

## 工作區精簡版

| 測試 | 操作與預期 |
|---|---|
| TPM-10 | 使用私人工作區、範例帳號及擁有者流程測試登入、舊書籤與登出。檢查 Viewer 無新增按鈕，非管理員無使用者管理和稽核。未授權操作由 API 拒絕。 |
| TPM-11 | 點四項指標比對筆數與目的頁。貼 Email 進入分析，確認四區、完整規格與版本切換。從專案切換五個分頁，檢查跨頁需求編號、工作前置關係與驗收。 |
| TPM-12 | 在記憶體資料庫建立範例兩次，確認不重複、不覆蓋人工修改。用另一租戶與另一會議擁有者查閱，確認隔離。模擬 400 天後建立新範例仍只出現一件逾期工作。 |

[執行結果與瀏覽器檢查](Workday_UX.md#本機驗證)

## 交付整合回歸

1. 在隔離 SQLite 及 PostgreSQL 16 驗證舊任務升級、重跑遷移與 Alembic check。核對截止日、修訂號、兩個預估欄位的空值。
2. 執行 `python -m pytest -q`。確認循環、平行匯流、缺資料、緩衝、重新計算、組織隔離、權限及舊版本證據拒絕。以相同專案核對 briefing、quality 和 release 的結果。
3. 在 frontend 執行 `npm test` 及 `npm run e2e`。檢查 1440、768、390 像素、深淺色、雙語、過期 CI、缺陷重測、回復方案與發布紀錄。重建截圖時在執行 E2E 前設定 SF_CAPTURE=1。
4. 外部沙箱依[服務驗證程序](28_Delivery_Review.md)個別取得授權，記錄資料來源和版本，不以替身測試取代真實憑證驗證。

## 多案交付協調

1. 驗證週日和週一、同名不同成員、同案多筆、跨案、暫停及不同租戶。預估日移到兩週外後，該筆不參與提醒。
2. 由 PM 提出、管理員受派、其他角色嘗試結案。預期只有受派者能選定方案，撤回後不能重複決策。核對中英文週報和日期篩選。
3. 模擬 Jira 同步失敗後恢復。驗證核對提示隨狀態改變。單一需求有多條驗收條件時試算只算一筆需求，仍保留共用任務及跨需求前置工作。
4. 本機結果見[開發狀態](../DEVELOPMENT_STATUS.md)。Bedrock 僅使用合成輸入，Lambda ZIP 整合測試使用隔離 PostgreSQL。

## 每日分工與會議追蹤

1. 同一需求建立甲、乙兩項任務，分派不同人。乙受阻，將甲分別改為逾期、今日到期、未來到期及與乙同日。比對總覽、任務連結、負責人、日期與專案最近交期。另有待決策時核對助手來源及預覽。
2. PM 建立私人會議，取消追蹤應不留任務。確認後重送只建立一次。以第二項待辦連到它，在看板標為完成。回會議應同步顯示完成，追蹤信草稿排除已完成項。
3. 驗證他人、其他組織、無效會議、唯讀權限、不同專案及未確認的請求均被拒絕。檢查團隊看板不含私人決議。既有連結不可用私人待辦覆寫任務狀態。
4. 執行 `tests/test_tpm_followup.py`、`src/focus/Today.test.ts` 和 `e2e/tpm-handoff.spec.ts`。完整檢查見[工作流程複查](34_TPM_Workflow_Check.md)。
