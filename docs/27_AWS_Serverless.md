# SpecFlow AI 無伺服器試點

[部署範本](../infra/serverless.yaml) · [本機打包](../infra/package-serverless.ps1) · [隔離測試](../infra/test_serverless.py)

適合少量使用、需要保留 PostgreSQL 的團隊。預設網站及定時同步關閉。試點使用獨立的空白資料庫，保留應用程式現有帳號、邀請和角色設計，不會搬移本機帳號、需求、資料庫或金鑰。依使用者本次明確授權，東京區已部署私用示範站。以下區分本次配置與通用正式設定。

## 已部署的示範站

- CloudFormation 堆疊為 `specflow-showcase`，區域 `ap-northeast-1`。參數為 `DemoWorkspace=true`、`ExpressDatabase=true`、`EnableSite=true`、`EnableSchedule=false`。在堆疊輸出查閱 SiteUrl。不要重建分發或更換資料庫。再次部署時沿用這些參數和相同堆疊，先檢查變更集沒有資源替換。
- 網站入口可由任何網路開啟，未登入時可查看空白頁面預覽。私人工作區限指定信箱和網站密碼登入。API、S3 和資料庫仍由 CloudFront 來源驗證、擁有者 Cookie、會員角色與租戶權限保護。
- 舊版單一 IP 模式才使用下列工具。若仍部署舊規則，在信任的新網路上，於專案根目錄執行 `./infra/update-demo-ip.ps1 -CheckOnly` 核對。確定要取代舊位址才執行 `./infra/update-demo-ip.ps1`。工具檢查帳號、區域、堆疊及模式，保留其他參數。此輪只測過核對及相同 IP 路徑。不可把 IP、登入金鑰、AWS 認證或含憑證的日誌加入版本庫。
- 實際使用 Aurora PostgreSQL 17.9 Express，容量 0 至 2 ACU、閒置 300 秒自動暫停、備份一天。引擎版本由 Express 選擇，範本的 EngineVersion 用於一般路徑。VPC 內的遷移函數透過 IAM 取得限時登入，應用程式角色只讀取執行時所需機密。查詢已確認儲存加密型態為 sse-rds。[AWS 儲存狀態欄位](https://docs.aws.amazon.com/AmazonRDS/latest/APIReference/API_DBCluster.html)
- 本次建立時，執行個體顯示未公開，叢集仍經由 IAM 閘道。確認執行個體所在區域有私有子網後，以 [ModifyDBCluster](https://docs.aws.amazon.com/AmazonRDS/latest/APIReference/API_ModifyDBCluster.html) 設定 EnableVPCNetworking 為真、EnableInternetAccessGateway 為假、指定 StorageNets 與 StorageSG。重新建立時依[官方 Express 說明](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/CHAP_GettingStartedAurora.AuroraPostgreSQL.ExpressConfig.html)再次檢查。只有叢集為 available、VPCNetworkingEnabled 為真、InternetAccessGatewayEnabled 為假、實際子網群組及安全群組符合範本後才執行遷移。
- 網站入口曾維持關閉直到遷移完成。已驗證單一地址規則，拒絕其他位址、直接 API 和匿名 S3 讀取。這些是早期單一 IP 試點的測試。現行站台為公開預覽及擁有者登入。首次登入可能需要等待資料庫恢復。
- 帳戶為 AWS 免費方案。於帳單控制台核對剩餘額度及截止日，任一先到都會影響存取。[AWS 帳戶方案說明](https://docs.aws.amazon.com/awsaccountbilling/latest/aboutv2/free-tier-plans.html)。若需長期保留，由帳號擁有者自行評估升級、預算警示與額外備份。此輪未改帳戶方案。

## 登入與現場展示

已綁定信箱的站台請從「登入工作區」或 `/login` 開啟私人登入頁。舊網址 `/login?owner=1` 仍可使用。輸入指定信箱與網站密碼，請勿輸入郵件服務的密碼。這是使用信箱作為帳號，沒有 Google OAuth 或郵件驗證碼。忘記密碼時由已登入 AWS 的管理電腦重設，指定信箱會保留。

限管理員在已發布新版後呼叫 `infra/owner_settings.py` 的 `enable_email`。從受信任的本機輸入取得指定信箱，禁止把實值放入命令列、前端、Git 或日誌。綁定只允許從未綁定狀態執行一次。登入紀錄保存正規化信箱的摘要，切換時換發工作階段金鑰。所有舊登入、`owner` 和標頭登入失效。核對原密碼仍可登入、其他信箱拒絕及登出後無法讀取帳號。切換後不能回復只認得舊格式的版本。

Windows 私人展示與 IP 更新工具共同讀取 Git 忽略的 `.local/owner-site.json`。原電腦已保存此設定。換電腦或重新複製專案後，請先在專案根目錄建立該檔，將以下示意值換成原堆疊輸出的 SiteUrl 與指定 AWS 帳號末四碼。不要填入密碼或存取金鑰。若缺少設定、帳號或站台不符，工具會停止。

```json
{"SiteUrl":"https://<原分發網域>","AccountSuffix":"<帳號末四碼>"}
```


1. 在自己電腦確認 AWS CLI 的 default 設定檔已登入。雙擊「開啟私人展示.cmd」直達擁有者登入頁。保留系統密碼時，請在 60 秒內於密碼欄按 Ctrl+V 並登入。工具會清除未被取代的剪貼簿內容。使用自訂密碼時，由你自行輸入，工具不複製任何內容。請勿在螢幕分享期間操作密碼。
2. 登入後使用工作總覽。分享前從頭像開啟私人展示選單，按「開始展示」切換成不需登入的隔離範例。原工作區將鎖定。結束展示後請確認瀏覽器回到公開頁面。
3. 變更密碼時，雙擊「設定網站密碼.cmd」。只在本機遮蔽視窗輸入兩次 15 至 128 個字元，按取消可退出。成功切換後舊密碼及舊登入立即失效。保留舊密碼的使用者不需操作。工具依賴後端虛擬環境和具 AWS Login 支援的 boto3，可用專案內的 .local/deploy-lib。驗證設定可執行 backend/.venv/Scripts/python.exe -I -X utf8 infra/owner_settings.py --check。
4. 初次升級先確認既有密碼版本，僅為原版新增 SPECFLOW_OWNER 標籤。沒有該標籤時停止更新，禁止從其他版本自動取代。使用者自訂時只保存 Argon2id 驗證資料及新的工作階段金鑰。管理端的 AWSCURRENT 保持原位。回復程式時必須保留新登入程式，避免重新接受系統密碼。參考 [AWS 版本標籤](https://docs.aws.amazon.com/secretsmanager/latest/apireference/API_UpdateSecretVersionStage.html)。

網站可在本機關機後繼續運作。也可在 AWS 東京區的 CloudFormation 查看 `specflow-showcase` 輸出，使用 SiteUrl 開啟網站，再選登入工作區。能讀取該機密或操作已登入電腦的人也可能取得存取權，應限制 AWS IAM 權限並保護裝置。本次沒有加入 MFA。新版 API 每次讀取指定的擁有者版本。切換密碼後應驗證舊密碼與工作階段失效。網站展示模式不會把密碼傳給任何觀眾。

只檢查 Windows 取密碼工具而不改動剪貼簿或啟動瀏覽器，可執行 `powershell.exe -NoProfile -STA -File infra/open-owner.ps1 -CheckOnly`。範例內容由 `backend/.venv/Scripts/python.exe -I infra/portfolio_snapshot.py` 以全新記憶體資料庫及 Mock 產生，寫入 `backend/app/presentation.json`。舊版若要更新案例日期，需重新產生、測試、打包及部署 Lambda。新版的日期行為見[介面改版更新程序](#本機介面改版的更新程序)。

## 請求如何處理

```mermaid
flowchart LR
  User[任何使用者] --> CF[CloudFront 公開入口]
  CF -->|靜態資產| S3[私有 S3]
  CF -->|同源 API| Gateway[HTTP API Gateway]
  Gateway --> Guard[Lambda 檢查來源及擁有者登入]
  Guard -->|開始展示並清除登入| Sample[唯讀範例]
  Guard -->|工作區| API[FastAPI 身分與角色驗證]
  API -->|工作 UUID| SQS[SQS]
  SQS --> AI[分析 Lambda]
  SQS -->|多次失敗| DLQ[失敗佇列]
  Timer[EventBridge Scheduler] --> Sync[同步 Lambda]
  API & AI & Sync --> PG[(私有 Aurora PostgreSQL)]
  Migration[手動遷移 Lambda] --> PG
```

- Vue 由 CloudFront 和私有 S3 提供。前端深層路徑導向 index.html，API 不快取。CloudFront 提供公開入口，API Lambda 檢查 CloudFront 傳入的來源密鑰後，應用程式再驗證 owner cookie、會員身分、角色及租戶。API Gateway 仍有可從網際網路連線的端點，缺少來源密鑰時回 403，無效要求也可能產生費用。限制讀取 CloudFront 設定的權限。
- 同一份 Python 3.12 ZIP 供四個函數使用。Mangum 轉接 API Gateway v2 和 FastAPI，停用常駐迴圈。[Lambda 官方 Python 執行環境](https://docs.aws.amazon.com/lambda/latest/dg/python-package.html)提供 boto3。每次資料庫工作結束即斷線，使用 RDS 憑證鏈驗證主機。
- Lambda 位於兩個雙棧子網路。資料庫走私有 IPv4。Secrets Manager 和 SQS 透過 IPv6 對外 HTTPS，沒有建立 NAT Gateway、RDS Proxy 或常駐主機。實機需確認[雙棧 Lambda](https://docs.aws.amazon.com/lambda/latest/dg/configuration-vpc.html)、DNS、[東京 SQS 端點](https://docs.aws.amazon.com/general/latest/gr/sqs-service.html)和 Secrets Manager 可達。僅提供 IPv4 的第三方服務需要另行規劃出口。
- 分析工作使用單筆投遞，SQS 只保存 UUID。領取時核對工作所屬組織、角色、版本及分析模式。領取成功後才呼叫提供者。結果仍由現有版本、使用量及稽核紀錄保存。尚未領取的傳輸錯誤會回復先前需求狀態。領取後若程序突然中斷，重送不會再次付費分析，請在五分鐘後檢查分析紀錄再執行復原。失敗佇列需由維運檢視，沒有自動重放。
- 同步排程選用台北時間週一至週五 09:00 到 17:45，每 15 分鐘執行一次。沿用 Jira 和 GitHub 到期篩選、去重與異常處理。試點預設 Mock，第三方 Live、Webhook 公開入口、Cognito 和外部付費模型均未啟用。單一 IP 限制也會擋下外部 Webhook。
- 未帶擁有者 Cookie 的 API 請求（`GET /api/access` 與 `/api/owner/*` 除外）由 Lambda 直接回 401，不讀取 Secrets Manager。擁有者密碼紀錄在每個容器最多沿用 60 秒，更換網站密碼後最慢 60 秒在所有容器生效，期間舊密碼與舊登入仍可能有效。
- 確認來源密鑰後，Lambda 以 CloudFront 附加在 `X-Forwarded-For` 末端的連線位址作為使用者來源，忽略使用者自帶的前段位址及 API Gateway 附加的節點位址。`/api/owner/unlock` 每個來源位址每分鐘最多 10 次，各容器分別計算，超過時回 429 並附 `Retry-After: 60`。
- 應用程式登入端點（含 `/api/access/token`）每個來源位址每分鐘 20 次，與一般請求分開計數。一般請求同時依工作階段（`API_REQUESTS_PER_MINUTE`，預設 600）及來源位址（`API_IP_REQUESTS_PER_MINUTE`，預設為前者的五倍）限制。
- 管理員金鑰與邀請碼須先以 `POST /api/access/token` 換發 12 小時工作階段，原值不能直接呼叫 API。邀請碼自簽發起 72 小時內有效，逾期需由管理員重新產生（`POST /api/members/{id}/invite`）。停用成員（`DELETE /api/members/{id}`）會撤銷工作階段、邀請碼與密碼登入，名單保留原角色並標示已停用。
- CloudFront 的頁面與 API 回應套用 `SecurityHeaders` 回應標頭政策，內容與 `frontend/nginx.conf` 相同：`Content-Security-Policy`、`Strict-Transport-Security`、`X-Content-Type-Options: nosniff`、`X-Frame-Options: DENY`、`Referrer-Policy: no-referrer`、`Permissions-Policy` 及 `Cross-Origin-Opener-Policy`。範本變更須依下文手動 `sam deploy` 才會生效。

## 先在本機驗證

使用 Windows PowerShell、Docker Desktop、Python 3.12、Node 和已安裝的前後端依賴。在專案根目錄執行下列指令。打包需下載公開映像、依賴與 RDS 公開 CA 憑證，不需 AWS 登入。

```powershell
./infra/package-serverless.ps1
$env:SAM_CLI_TELEMETRY='0'
uvx --from aws-sam-cli sam validate --lint --region ap-northeast-1 --template-file infra/serverless.yaml
uvx --from cfn-lint cfn-lint --regions ap-northeast-1 --template infra/serverless.yaml
backend/.venv/Scripts/python.exe infra/test_serverless.py
```

產物為 .local/serverless/lambda.zip 和 frontend/dist。驗證程式使用全新的 Docker 內部網路及記憶體資料庫，不開放主機埠。以本機替身傳遞金鑰和佇列，全新資料庫只初始化一次並確認既有資料庫不能再次初始化，使用權限受限帳號驗證登入、分析、重複訊息及排程。沒有驗證 AWS IAM、實際 TLS 連線或帳單。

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

2. 先保持入口與排程關閉。SAM 可能建立部署用 S3 儲存桶。審閱變更集，不接受不明的刪除或取代。先確認遷移成功再上傳純靜態資產。管理員登入金鑰僅由獲授權人員在 Secrets Manager 讀取，不輸出至終端紀錄或對話。`{"action":"migrate"}` 只初始化沒有任何資料表的全新資料庫；既有資料庫會回錯誤且不變更，結構升級一律改用 `infra/upgrade_backend.py`。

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

範本提供選用的預算警示。部署時填入 `BudgetEmail`（可另設 `BudgetLimitUSD`，預設 10 美元）會建立每月成本預算，實際花費達 80% 及 100% 時寄信通知。預算以整個 AWS 帳號計算，不只此堆疊。`BudgetEmail` 留空時不建立任何資源。[AWS Budgets 說明](https://docs.aws.amazon.com/cost-management/latest/userguide/budgets-managing-costs.html)

## 本機介面改版的更新程序

2026 年 12 月 21 日的改版只在本機完成。上方「登入與現場展示」仍描述先前已部署的站台。以下步驟僅在擁有者另行同意更新與相關費用後執行。請勿把建立新站台的參數直接套到既有站台。

1. 在原專案備存上一版 ZIP、前端靜態檔和範本。核對既有資料庫備份與可用還原點。用 `./infra/package-serverless.ps1` 產生 `.local/serverless/lambda.zip` 及 `frontend/dist`，執行 `backend/.venv/Scripts/python.exe infra/test_serverless.py`。記錄套件雜湊。本輪沒有新增遷移，部署前仍要比對線上 Alembic 版本與工作區現有版本。
2. 檢查帳戶、東京區 `ap-northeast-1` 及既有堆疊 `specflow-showcase`。從堆疊查回目前的 `EngineVersion` 和其他參數。沿用 `ExpressDatabase=true`、`DemoWorkspace=true`、`EnableSite=true`、`EnableSchedule=false`。`ViewerIPv4` 僅為既有堆疊相容參數，不再作為入口限制。若有差異先查明原因。保留原資料庫、CloudFront、擁有者密鑰和 owner login。不可將金鑰、本機資料庫或截圖資料夾上傳。
3. 用現有 SAM 範本和原堆疊參數產生待審的 CloudFormation 變更集。先檢查是否有刪除、替換、權限擴大或額外資源。確認符合預期才執行。先更新後端，待站台登入、`/api/me` 與 `/api/briefing` 成功，再切換前端。不要在雲端執行 `backend/preview.py` 或本機範例初始化。
4. 依上文的 S3 指令從既有堆疊輸出取得 `AssetsBucket`，先同步 `frontend/dist` 中除 `index.html` 外的檔案，最後單獨上傳 `index.html`。保留舊資產。使用原有 `DistributionId` 清除入口與標誌的快取，檢查 `/`、`/index.html`、`/logo.svg` 與舊書籤。若曾對其他路徑個別快取 HTML，也需重新整理相應路徑。
5. 由允許的 IP 測試匿名鎖定、擁有者登入、總覽、週報、舊網址、跨分頁登出及權限限制。新版本登入後先到工作總覽。要現場分享時，先停止畫面分享，從頭像 →「私人展示選單」→「開始展示」進入僅含三筆合成案例的分頁，確認內容後再分享該頁。展示快照按當天日期平移，五個本機可編輯專案不會跟著上傳。若要更改快照的內容才需重新產生 JSON。
6. 若驗證失敗，先復原舊前端入口和靜態檔，再將舊 ZIP 與範本部署回同一堆疊，重新整理快取並再測登入和存取限制。沒有資料庫異動時無須還原使用者資料。


## GitHub 自動更新私用站

公開入口顯示空白預覽。私人工作區仍需 owner 登入。推送到 `main` 後，從 [GitHub Actions](https://github.com/Katherine623/specflow-ai/actions/workflows/ci.yml) 查看該提交的 `test` 和 `Deploy private site`。Pull Request 和其他分支只做測試。測試或打包失敗時不會啟動部署。請確認部署工作最後一步及摘要有該提交的 SHA，過時的提交會略過。部署程式會比對建置檔中的 specflow-release 與 GitHub 提交，若不一致會在寫入站台前停止。

1. [工作流程](../.github/workflows/ci.yml) 執行後端、前端、Chromium、PostgreSQL 與向量搜尋測試，另執行部署保護測試。主分支通過後會打包並以獨立容器驗證 Lambda。測試工作沒有部署權限。傳給部署工作的成品只含 Lambda ZIP 與前端建置檔，保存一天。請勿將機密放到前端、映像檔或測試輸出。
2. 單一部署工作使用 [GitHub OIDC](https://docs.github.com/en/actions/how-tos/secure-your-work/security-harden-deployments/oidc-in-aws) 取得 AWS 短期身分。信任政策核對 GitHub 的儲存庫固定識別碼、main 分支、工作流程名稱與受眾。[設定程式](../infra/setup-delivery.ps1) 讀取原堆疊的目標，只在 GitHub Actions 保存角色參照與部署目標 `SPECFLOW_ROLE_ARN`、`SPECFLOW_TARGETS`。不保存 AWS 長期存取金鑰。已設定的站台不用重跑初始設定。
3. [部署程式](../infra/deploy.py) 先核對站台類型、登入設定和舊版 ZIP，再比較 Alembic 遷移檔。分批上傳帶雜湊的靜態檔，逐一更新 Analysis、Sync 和 Http 程式，確認雜湊後才發布入口。最後更新 CloudFront 快取。不更新 Migrate，不執行資料庫遷移，不變更 IAM、IP、密碼、排程或網路。舊前端資產保留。若遷移有異動會先停止，需審核相容性並另行授權部署。基礎設施範本變動也要另外審查。日後手動更新 SAM 堆疊時，請重新打包目前已核准的程式，防止範本指向較舊的 ZIP。
4. 短期身分直接授權更新指定 Lambda 程式及站台檔案。可寫入 main 的人會影響實際服務。合併前請審查程式、工作流程和相依套件。網站登入密碼不提供給 CI。部署後應以乾淨瀏覽器確認公開預覽、擁有者登入與登出。
5. 暫停後續部署時，將儲存庫 Settings → Secrets and variables → Actions → Variables 的 `SPECFLOW_DEPLOY` 改為 `disabled`，設回 `enabled` 即可恢復下次推送。已開始的執行不會因此中止。發生更新錯誤時會在同一工作內嘗試回復已變動的入口和 Lambda。若工作遭中斷、逾時或回復不完整，需檢查各函式版本和站台入口。經核准後可用 `git revert` 還原造成問題的程式，再推送到 main。GitHub Actions 和 AWS 用量可能產生費用。

GitHub Actions 只更新三個 Lambda 的程式及網站靜態檔，不會套用 `infra/serverless.yaml` 的變更。預算警示、CloudFront 安全標頭與 Bedrock 參數等範本調整，須由管理員在本機手動執行 `sam deploy`。部署會以範本內容覆寫 Http 與 Analysis 的環境變數，因此先讀回線上值，部署時逐一傳入，部署後再核對：

```powershell
$stack = 'specflow-showcase'
$fn = @{}
(aws cloudformation describe-stack-resources --stack-name $stack --query 'StackResources[?ResourceType==`AWS::Lambda::Function`].[LogicalResourceId,PhysicalResourceId]' --output json | ConvertFrom-Json) | ForEach-Object { $fn[$_[0]] = $_[1] }
$before = @{}
foreach ($name in 'Http','Analysis') {
  $before[$name] = aws lambda get-function-configuration --function-name $fn[$name] --query 'Environment.Variables' --output json | ConvertFrom-Json
}
$before.Http.OWNER_BEDROCK_ENABLED; $before.Http.BEDROCK_MODEL_ID; $before.Analysis.BEDROCK_BRIDGE_ARN
aws cloudformation describe-stacks --stack-name $stack --query 'Stacks[0].Parameters' --output table
```

1. 以 main 目前通過的版本執行 `./infra/package-serverless.ps1` 重新打包，避免範本指向較舊的 ZIP。
2. 執行 `uvx --from aws-sam-cli sam deploy --template-file infra/serverless.yaml --stack-name $stack --resolve-s3 --capabilities CAPABILITY_IAM --confirm-changeset --region ap-northeast-1 --parameter-overrides ...`。參數須包含上表查回的所有現有值，再加上線上的 Bedrock 值：`OwnerBedrockEnabled=true`、`BedrockModelId=amazon.nova-lite-v1:0`、`"BedrockBridgeArn=$($before.Analysis.BEDROCK_BRIDGE_ARN)"`。線上未啟用 Bedrock 時保留預設值。需要預算警示時另加 `BudgetEmail=<通知信箱>`。
3. 審閱變更集：應新增 `SecurityHeaders`（填入信箱時另有 `CostBudget`），並修改 `Distribution`、`Http`、`Analysis`；重新打包後其他函式也可能顯示程式更新。不得出現資源替換或刪除，否則取消。
4. 部署後逐項比對環境變數及回應標頭，有差異時立即以原值重新部署：

```powershell
foreach ($name in 'Http','Analysis') {
  $after = aws lambda get-function-configuration --function-name $fn[$name] --query 'Environment.Variables' --output json | ConvertFrom-Json
  $diff = Compare-Object ($before[$name].PSObject.Properties | ForEach-Object { "$($_.Name)=$($_.Value)" }) ($after.PSObject.Properties | ForEach-Object { "$($_.Name)=$($_.Value)" })
  if ($diff) { $diff; throw "$name 環境變數與部署前不同" }
}
$site = aws cloudformation describe-stacks --stack-name $stack --query "Stacks[0].Outputs[?OutputKey=='SiteUrl'].OutputValue" --output text
curl.exe -sI $site | Select-String 'content-security-policy|strict-transport-security|x-frame-options|permissions-policy'
```


## 既有站台的交期欄位升級

交期版從 `7d2b4c3a1e90` 升至 `8ea13df409ce`。只增加允許空值的預計完成日和剩餘工期。

### 專案決策與私人 AI 工作的維護範圍

升級工具接受由 `8ea13df409ce` 經 `0265dab31ff8` 到 `9c21ae7d47a6`，也可從已具備專案決策的中間版本升級。這兩次遷移只新增 `project_decisions`、`advice_jobs` 及索引，既有執行角色可查詢、新增及更新。回復程式時保留新表與紀錄。GitHub Actions 沒有遷移權限。若原同步或遷移函式的內容與 HTTP 套件不同，先分別下載、核對原始碼差異與相同的資料庫遷移內容。核准後額外指定 `--reviewed-sync` 及 `--reviewed-migrate` 的原套件 SHA-256，工具分別備份。可用 `--package` 指定核對過的本機候選套件。

1. 核對目標站、還原點與排程。先用隔離 PostgreSQL 測試 Lambda ZIP 升級、重跑與失敗回復。保留已審核 ZIP 的 SHA-256。
2. 由管理員在專案根目錄以已安裝 AWS SDK 的本機 Python 執行 `python infra/upgrade_backend.py prepare --sha256 <核准雜湊>`。備存原套件、入口和圖示，更新專用遷移函式，再唯讀檢查線上版本。這一步會更新 AWS 函式，未變更資料庫內容。
3. 在已授權的維護作業中以相同雜湊執行 `python infra/upgrade_backend.py apply --sha256 <核准雜湊>`。核對站台、套件、近期還原點與登入版本，再於同一筆交易中鎖定版本、升級及檢查資料表。失敗回滾，不重設密碼、不初始化資料、不執行降級。驗證成功才更新後端。若呼叫中斷先查實際版本，禁止直接重送。參考 [Alembic 共用交易](https://alembic.sqlalchemy.org/en/latest/cookbook.html#sharing-a-connection-across-one-or-more-programmatic-migration-commands)。
4. 以相同程式碼執行正常 main 部署。比較線上 HTML 中的 specflow-release、Actions 成功提交和後端套件。確認原使用者可登入、工作總覽可讀、登出後無權讀取工作區。若前端發布失敗保留舊入口。欄位均可為空，舊程式仍能使用。若需要回復，保留新增欄位中的資料，並先確認登入版本相容。

## 私人站的 Amazon Bedrock

在右上角登入後，從「新增需求」按「AI 分析需求」。送出前會詢問是否同意將需求原文和歷次澄清問答送到東京區。取消不送出，儲存草稿不呼叫模型。請先移除個資、密碼和機密。輸入欄本身含有的資訊也會跟著送出。既有分析仍保留原供應商。系統不會自動重跑舊資料。

- 私人站的 PM 或管理員在主要工作區可使用 Amazon Nova Lite，舊連結及擁有者登入機制不變。未登入、唯讀角色、其他租戶及未明確確認的請求均無法使用此付費路徑。Jira 繼續模擬。工作區先查出可見紀錄，助手、今日優先順序、風險與延期、提案及版本影響、中英文週報、追問信與測試案例可在預覽內容後使用 Bedrock。週報一次生成兩種語言。開啟頁面、切換日期、查詢工作區資料與取消預覽都不推論。
- 系統保留全域 `AI_MODE=mock`。只對東京區受保護的私人站啟用 `OWNER_BEDROCK_ENABLED=true` 和 `BEDROCK_MODEL_ID=amazon.nova-lite-v1:0`。Http 須具備擁有者驗證與佇列設定，Analysis 另需 `BEDROCK_BRIDGE_ARN`。前端不接觸 AWS 金鑰。一般開發環境不會觸發此路徑。
- 上述三項 Bedrock 設定已改為範本參數 `OwnerBedrockEnabled`、`BedrockModelId`、`BedrockBridgeArn`，預設不啟用。每次手動 `sam deploy` 都須依「GitHub 自動更新私用站」的步驟傳入線上值，否則部署會移除這些設定。
- [東京區模型](https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-amazon-nova-lite.html)由獨立、無公開網址的 Lambda 使用 Converse 呼叫。分析工作經 [Lambda 雙堆疊端點](https://docs.aws.amazon.com/general/latest/gr/lambda-service.html)同步呼叫此函式。只有分析角色取得新增的呼叫權限。推論角色只允許指定模型，不讀網站資料庫。沒有新增常駐 NAT 或公開 API。
- SpecFlow AI 無每日推論次數上限，使用者逐次確認，依實際使用量計費，費用無固定上限。保留來源驗證、權限檢查、輸入長度、短時間流量保護和逾時。模型不再存取 SSM 計數器，既有歷史參數保持原狀。逾時或格式不符時仍可能計費，背景工作不自動再次請求推論。
- 本機執行 `python infra/render_bedrock.py .local/owner-bedrock.yaml` 產生含程式碼的 CloudFormation 範本，輸出必須使用新檔名。部署獨立推論堆疊時使用產出檔及目前的 AnalysisRole，避免直接套用未填入程式的來源範本。一般網站部署不會更新這個獨立堆疊，應另外核對模型與提示版本。
- 停用時先關閉 Http 上的擁有者推論開關，再核對佇列及 Analysis。緊急情況可同時關閉兩處以取消未領取的工作。既有正在執行的請求仍可能計費。不得為回復功能而調整登入或資料庫。
