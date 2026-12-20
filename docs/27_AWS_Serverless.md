# SpecFlow AI 無伺服器試點

[部署範本](../infra/serverless.yaml) · [本機打包](../infra/package-serverless.ps1) · [隔離測試](../infra/test_serverless.py)

適合少量使用、需要保留 PostgreSQL 的團隊。預設網站及定時同步關閉。試點使用獨立的空白資料庫，保留應用程式現有帳號、邀請和角色設計，不會搬移本機帳號、需求、資料庫或金鑰。未建立 AWS 資源。

## 請求如何處理

```mermaid
flowchart LR
  User[指定 IPv4 使用者] --> CF[CloudFront 驗證來源 IP]
  CF -->|靜態資產| S3[私有 S3]
  CF -->|同源 API| Gateway[HTTP API Gateway]
  Gateway --> API[FastAPI Lambda]
  API -->|工作 UUID| SQS[SQS]
  SQS --> AI[分析 Lambda]
  SQS -->|多次失敗| DLQ[失敗佇列]
  Timer[EventBridge Scheduler] --> Sync[同步 Lambda]
  API & AI & Sync --> PG[(私有 Aurora PostgreSQL)]
  Migration[手動遷移 Lambda] --> PG
```

- Vue 由 CloudFront 和私有 S3 提供。前端深層路徑導向 index.html，API 不快取。CloudFront 函數限制單一 IPv4，API Lambda 檢查 CloudFront 傳入的來源密鑰後，應用程式再驗證個人身分及租戶。API Gateway 仍有可從網際網路連線的端點，缺少來源密鑰時回 403，無效要求也可能產生費用。限制讀取 CloudFront 設定的權限。
- 同一份 Python 3.12 ZIP 供四個函數使用。Mangum 轉接 API Gateway v2 和 FastAPI，停用常駐迴圈。[Lambda 官方 Python 執行環境](https://docs.aws.amazon.com/lambda/latest/dg/python-package.html)提供 boto3。每次資料庫工作結束即斷線，使用 RDS 憑證鏈驗證主機。
- Lambda 位於兩個雙棧子網路。資料庫走私有 IPv4。Secrets Manager 和 SQS 透過 IPv6 對外 HTTPS，沒有建立 NAT Gateway、RDS Proxy 或常駐主機。實機需確認[雙棧 Lambda](https://docs.aws.amazon.com/lambda/latest/dg/configuration-vpc.html)、DNS、[東京 SQS 端點](https://docs.aws.amazon.com/general/latest/gr/sqs-service.html)和 Secrets Manager 可達。僅提供 IPv4 的第三方服務需要另行規劃出口。
- 分析工作使用單筆投遞，SQS 只保存 UUID。領取時核對工作所屬組織、角色、版本及分析模式。領取成功後才呼叫提供者。結果仍由現有版本、使用量及稽核紀錄保存。尚未領取的傳輸錯誤會回復先前需求狀態。領取後若程序突然中斷，重送不會再次付費分析，請在五分鐘後檢查分析紀錄再執行復原。失敗佇列需由維運檢視，沒有自動重放。
- 同步排程選用台北時間週一至週五 09:00 到 17:45，每 15 分鐘執行一次。沿用 Jira 和 GitHub 到期篩選、去重與異常處理。試點預設 Mock，第三方 Live、Webhook 公開入口、Cognito 和外部付費模型均未啟用。單一 IP 限制也會擋下外部 Webhook。

## 先在本機驗證

使用 Windows PowerShell、Docker Desktop、Python 3.12、Node 和已安裝的前後端依賴。在專案根目錄執行下列指令。打包需下載公開映像、依賴與 RDS 公開 CA 憑證，不需 AWS 登入。

```powershell
./infra/package-serverless.ps1
$env:SAM_CLI_TELEMETRY='0'
uvx --from aws-sam-cli sam validate --lint --region ap-northeast-1 --template-file infra/serverless.yaml
uvx --from cfn-lint cfn-lint --regions ap-northeast-1 --template infra/serverless.yaml
backend/.venv/Scripts/python.exe infra/test_serverless.py
```

產物為 .local/serverless/lambda.zip 和 frontend/dist。驗證程式使用全新的 Docker 內部網路及記憶體資料庫，不開放主機埠。以本機替身傳遞金鑰和佇列，執行兩次遷移，使用權限受限帳號驗證登入、分析、重複訊息及排程。沒有驗證 AWS IAM、實際 TLS 連線或帳單。

## 經授權後的雲端程序

下列動作會寫入 AWS 或產生費用。執行前確認授權帳號、部署區域、可信任的固定 IPv4、成本及備份。使用新堆疊，禁止對現有其他專案資料庫執行。

1. 唯讀檢查目標區域支援的版本。選擇仍受支援、提供 db.serverless 且最低容量為 0 的 PostgreSQL 16 小版本。確認預算、可用區、Lambda 配額和組織政策允許建立相關資源。

```powershell
$env:AWS_PROFILE='default'
$env:AWS_DEFAULT_REGION='ap-northeast-1'
aws sts get-caller-identity --query Account
aws rds describe-db-engine-versions --engine aurora-postgresql --query 'DBEngineVersions[?ServerlessV2FeaturesSupport.MinCapacity==`0`].EngineVersion'
$version = Read-Host '已核對的 Aurora PostgreSQL 16 版本'
$viewer = Read-Host '允許瀏覽的單一 IPv4'
$stack = 'specflow-private'
$common = @('--template-file','infra/serverless.yaml','--stack-name',$stack,'--resolve-s3','--capabilities','CAPABILITY_IAM','--confirm-changeset','--region','ap-northeast-1')
```

2. 先保持入口與排程關閉。SAM 可能建立部署用 S3 儲存桶。審閱變更集，不接受不明的刪除或取代。先確認遷移成功再上傳純靜態資產。管理員登入金鑰僅由獲授權人員在 Secrets Manager 讀取，不輸出至終端紀錄或對話。

```powershell
uvx --from aws-sam-cli sam deploy @common --parameter-overrides "EngineVersion=$version" "ViewerIPv4=$viewer" EnableSite=false EnableSchedule=false
if ($LASTEXITCODE) { throw '停止部署' }
$values = @{}
(aws cloudformation describe-stacks --stack-name $stack --query 'Stacks[0].Outputs' --output json | ConvertFrom-Json) | ForEach-Object { $values[$_.OutputKey]=$_.OutputValue }
'{"action":"migrate"}' | Set-Content -Encoding ascii .local/serverless/action.json
$result = aws lambda invoke --function-name $values.MigrationFunction --payload fileb://.local/serverless/action.json .local/serverless/result.json | ConvertFrom-Json
if ($LASTEXITCODE -or $result.FunctionError -or !(Get-Content .local/serverless/result.json -Raw | ConvertFrom-Json).migrated) { throw '遷移失敗' }
aws s3 sync frontend/dist/ "s3://$($values.AssetsBucket)/" --exclude index.html
if ($LASTEXITCODE) { throw '靜態資產上傳失敗' }
aws s3 cp frontend/dist/index.html "s3://$($values.AssetsBucket)/index.html" --cache-control no-cache --content-type text/html
if ($LASTEXITCODE) { throw '入口上傳失敗' }
```

3. 確認允許網站啟用後，執行同一條 sam deploy 指令，把 EnableSite 改成 true。等 CloudFront 完成更新並從 Outputs 取得 SiteUrl。第一次由指定 IP 在登入頁選「使用登入金鑰」，再建立具名帳號。確認不同 IP 與直接呼叫 API 都收到 403。用授權測試資料建立需求、關閉分頁再查看結果，確認不會重複建立版本。未經核准勿啟用排程或開放外部入口。
4. 監控 HTTP 5xx、Lambda 錯誤及逾時、SQS 最舊工作與失敗佇列、資料庫連線數和 ServerlessDatabaseCapacity。避免持續呼叫會查詢資料庫的健康檢查。記錄初次喚醒時間，請求逾時先核對資料狀態，勿盲目重送寫入。
5. 更新前保存上一版 ZIP、靜態檔案、範本及資料庫快照。回復時停用入口及排程，先確認佇列與資料表相容，再重新部署舊版，更新 CloudFront 快取。必要時由快照復原到獨立資料庫，驗證完成才切換。範本保留網站儲存桶，資料庫刪除政策為快照。停用網站或刪除堆疊均不保證清除所有費用。

## 成本

Aurora 設定 0 至 2 ACU，無連線五分鐘後可休眠。首次喚醒通常約 15 秒，長時間閒置可能更久。[AWS 休眠條件](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/aurora-serverless-v2-auto-pause.html)說明維護和其他例外。儲存、I/O、快照、Secrets Manager、日誌及流量仍可能收費。記得把排程喚醒時間算入預算，實際費用以 [Aurora 計價](https://aws.amazon.com/rds/aurora/pricing/)及目標帳號帳單為準。
