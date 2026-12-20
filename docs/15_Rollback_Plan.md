# 回退與資料恢復計畫
以下為操作計畫，未在使用者的展示庫進行覆蓋式復原。
## 變更前
在專案根目錄的 PowerShell 執行下列非破壞性備份。使用有時間戳的檔名。備份包含客戶資料，需妥善保管。
```powershell
$stamp = Get-Date -Format yyyyMMdd-HHmmss
New-Item -ItemType Directory -Force .local | Out-Null
docker compose exec -T db pg_dump -U specflow -Fc -f /tmp/specflow-$stamp.dump specflow
docker compose exec -T db pg_restore -l /tmp/specflow-$stamp.dump
docker compose cp "db:/tmp/specflow-$stamp.dump" ".local/specflow-$stamp.dump"
docker compose exec -T backend alembic current
docker compose images
```
## 發現異常
停止新寫入。確認審核中、Jira Creating、Jira Unknown 清單並記錄版本和遠端標籤。如服務無法正常工作，可執行 docker compose stop frontend backend，保留 db、pgdata 及 credentials。不要刪除 volumes 或自動重送外部操作。
## 恢復
1. 僅應用程式故障時，切換至相容的已保存原始碼或映像，先比對其 Alembic head，重建並檢查健康。
2. 資料毀損時，另建空白復原庫並從備份執行 pg_restore --exit-on-error。先核對租戶、版本數、關聯與 Jira Key，再由管理員批准切換。初始 migration 降版會移除資料表，禁止以此取代復原。
3. 對每個結果不明的版本執行對帳。外部成功、本機缺漏須回填，遠端已建立的議題不會因本機回退而消失。
4. 完成 AC-008、010、013、014、016 及登入冒煙測試，記錄實際復原時間與資料落差。RTO、RPO 仍待企業確認。

## Sprint 7–8 交付追蹤

先保留現有資料及 volumes。停止背景工作可設 JIRA_WORKER_ENABLED=false，停用 Live 讀取可設 JIRA_READ_ENABLED=false，停用簽章入口則移除 JIRA_WEBHOOK_SECRET 後重啟後端。若只需關閉特定企業的 Jira，可由該企業 Admin 關閉設定。保留四張交付表與未處理事件，復原時以最後成功資料和進度對帳核對。程式回退前需在隔離庫驗證舊版啟動時的 Alembic 相容性，切勿以直接降版或刪除 volumes 回退。
