# 雲端成本估算工作表
本次僅本機 Docker，沒有建立雲端資源或呼叫計費模型。以下用量是規劃假設，沒有即時報價、承諾或 ROI。地區、可用性等級、合約折扣與幣別待決。
|服務|假設一個月 730 小時的低流量試點|估算式|
|---|---|---|
|ECS Fargate|前後端各一個 0.5 vCPU、1 GiB 任務|730 vCPU 小時乘單價 + 1460 GiB 小時乘單價|
|RDS PostgreSQL|單一 DB、20 GiB、保留備份|730 乘機型時價 + 20 乘儲存月單價 + 額外備份與 I/O|
|S3|預留 5 GB，附件尚未支援|5 乘 GB 月價 + PUT 和 GET 次數費|
|CloudWatch|每月 2 GB 日誌，保留 30 天|擷取、保存、指標及告警各自計費|
|Secrets Manager|規劃 3 組機密|3 乘機密月價 + API 呼叫費|
|網路與入口|ALB、IPv4、連外路徑、傳出資料|時價、LCU、NAT 小時與實際 GB 費用加總|
|AI 與 Jira|假設每月 1000 次分析|每次輸入和輸出 token 依實測均值與單價換算，加授權座席費|
總月費為上表之和再加稅費與備援。正式試算前應以目標區域、架構、實測流量和供應商合約填入單價。若改多可用區、跨區備份或備援任務需重估。未經同意不建立資源。

## RC 雲端參考設計與成本

[CloudFormation 範本](../infra/aws-rc.yaml) 僅供審查。未建立、未部署或計費。DesiredCount 預設為零，實際建立網路服務、RDS 或其他資源仍會產生費用。

```mermaid
flowchart LR
  User[內網使用者] --> ALB[內部 ALB · TLS]
  ALB --> Web[Fargate 任務 · Nginx]
  Web --> API[同任務 FastAPI]
  API --> DB[(私有 RDS PostgreSQL)]
  Secrets[Secrets Manager] --> API
  Web --> CW[CloudWatch Logs]
  API --> CW
  Backup[授權的備份程序] -. 待配置 .-> S3[加密且禁止公開的 S3]
```

- 本機開發用 `docker compose up --build`。測試檢查用 `docker compose -f docker-compose.yml -f compose.test.yml config --quiet`，專案名稱 specflow-rc-test，5180／8011，停用排程與外部設定。Playwright 另使用 8010。正式參考檢查用 `docker compose -f docker-compose.yml -f compose.production.yml config --quiet`，專案名稱 specflow-rc-production，5190／8020，停用 Demo，須另備後端 ADMIN_TOKEN。保留不同專案與 volumes，所有埠限 loopback。
- AWS 需既有 VPC、跨可用區私有子網、受信網段、ACM 憑證、ECR 映像 digest、服務端點及應用資料庫密鑰 ARN。由 DBA 建立權限適當的資料庫使用者並配置 TLS 連線 URL，準備獨立遷移程序，再考慮提高任務數。參考 [ECS 與負載平衡器](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/alb.html) 和 [TaskDefinition](https://docs.aws.amazon.com/AWSCloudFormation/latest/TemplateReference/aws-resource-ecs-taskdefinition.html)。
- 日誌留存 30 天，RDS 預設備份 7 天並啟用刪除保護。S3 僅保留規劃資源，尚未接入匯出流程。模板限單任務，正式高可用需分離遷移、排程及頻率控制，補內部 DNS、憑證、警示、存取政策與備援演練。回復可切換前一個 task definition 和保留的資料庫副本，詳見[回復程序](15_Rollback_Plan.md)。
- 用目標區域當日報價。月估算為任務小時 ×（vCPU × 單價 + GB 記憶體 × 單價），再加 RDS 執行個體、儲存、IO、額外備份、ALB 小時與 LCU、S3 容量及請求、Secrets 數與呼叫、CloudWatch 寫入和留存、端點或 NAT、傳輸和模型實耗。分別代入低／預期／高情境，記錄幣別、日期與稅別。沒有報價、流量及真實用量時保持未估。
