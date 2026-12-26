# SpecFlow 私用 AWS 部署

目前狀態為本機完成部署前驗證。沒有建立付費資源、將程式傳至 AWS 或公開網站。這份手冊以一人或內部試用為範圍。雲端首次安裝預設空白，不會傳送本機需求或個人帳號。

## 方案

|適用階段|配置|注意事項|
|---|---|---|
|已有獲准使用的 Linux 主機|先查 CPU 架構、磁碟、記憶體、主機用途、Docker 與既有埠，核准後才安裝|避免影響現有 ERP。確認備份與額外流量費。|
|個人私用試點|東京 Lightsail，一台 Linux x86_64 主機，Docker Compose 跑應用及 PostgreSQL 16|[官方價格](https://aws.amazon.com/lightsail/pricing/) 的含公開 IPv4、2 GB RAM、60 GB SSD 套餐為每月 US$12，另計可能的稅、備份與超額流量。這是主機牌價，並非花費上限。|
|公司多人正式使用|[原有 ECS／RDS 範本](../infra/aws-rc.yaml)，私有子網、內部 ALB、憑證管理、獨立資料庫|參考[成本估算](16_Cloud_Cost_Estimation.md)。需另評估身分管理、網路、可用性與費用。|

## AWS 前置條件

先確認授權帳號、地區及費用，再建立資源。不要傳送 AWS 金鑰、登入網址、驗證碼或私鑰到對話。此環境的 default 使用 AWS CLI 的[主控台登入流程](https://docs.aws.amazon.com/cli/latest/userguide/cli-configure-sign-in.html)。在 PowerShell 中以使用者本人完成登入後確認帳號。

```powershell
aws login --profile default
aws sts get-caller-identity --profile default --query Account
aws lightsail get-instances --profile default --region ap-northeast-1 --query 'instances[].{Name:name,State:state.name}'
aws lightsail get-bundles --profile default --region ap-northeast-1 --query 'bundles[?isActive].{Id:bundleId,Price:price,Ram:ramSizeInGb}'
aws lightsail get-blueprints --profile default --region ap-northeast-1 --query 'blueprints[?isActive].{Id:blueprintId,Name:name}'
```

登入不代表已授權計費。選用其他設定檔時需明確核對帳號。主機區域需支援所選套餐和 Ubuntu 映像。2026-12-20 唯讀檢查確認東京區提供 small_3_0 與 ubuntu_24_04。建立前須再確認價格與可用性。若區域尚無專用 SSH 金鑰對，獲授權後在本機產生並保管私鑰，只將公鑰匯入目標區域。核准後可使用 [Lightsail CloudFormation](../infra/aws-pilot.yaml)，填入已核對的 Bundle、UbuntuBlueprint、區域中既有 SSH 金鑰對名稱與可信任管理端的單一 IPv4 /32。模板只允許來自該位址的 TCP 22，不開 HTTP、HTTPS、資料庫或應用服務埠。部署後再核對實際防火牆與主機 SSH 指紋。參考 [AWS instance 規格](https://docs.aws.amazon.com/AWSCloudFormation/latest/TemplateReference/aws-resource-lightsail-instance.html)。

## 本機打包與主機安裝

1. 在專案根目錄執行 `./infra/package-pilot.ps1`，從工作區建置 linux/amd64 單一映像，輸出在 .local/aws-pilot-時間。無需推 GitHub。套件含應用程式碼，限獲准的主機。不要傳輸整個工作目錄、.env、資料庫或 .aws。
2. 主機需有 Docker、Compose v2 和 Python 3。核准後透過已驗證的 SSH 連線，把套件目錄內的 specflow.tar、SHA256SUMS、install-pilot.sh 和 compose.aws.yml 上傳到專屬目錄。在主機該目錄執行 `sudo sh install-pilot.sh`。腳本會校驗映像和 Compose 檔案，首次安裝建立受限設定檔 /etc/specflow/pilot.env。資料庫以獨立具名 volume 持久化。資料庫與網站同機，主機失效會同時中斷兩項服務。
3. 以自己的金鑰與 IPv4 代入 PowerShell 變數。使用 SSH 將私用網站轉發至本機。

```powershell
ssh -i $KeyFile -N -o ExitOnForwardFailure=yes -L 127.0.0.1:18080:127.0.0.1:18080 "ubuntu@$HostIp"
```

4. 保留 SSH 視窗，僅在通道啟動後瀏覽 `http://127.0.0.1:18080` 及 `/api/health`。由管理員在受保護的終端取得 SPEC_ADMIN_TOKEN，選「使用登入金鑰」登入。將 root 設定檔與備份交由受控位置保存。切勿把服務金鑰放進 Git、登入截圖、主機啟動紀錄或聊天。日常使用可建立具名成員並以邀請碼設定密碼。正式設定禁自助註冊、Demo 帳號、對外文件及背景整合。
5. 暫停部署前先在加密且獨立的備份區驗證資料庫可還原，保留前一版映像。試點模板設為 Retain，刪除 CloudFormation 堆疊仍可能留下計費主機。依 [Lightsail 計費規則](https://docs.aws.amazon.com/lightsail/latest/userguide/amazon-lightsail-frequently-asked-questions-faq-billing-and-account-management.html)，停機仍計費。停用時需另行確認備份、資料保留、刪除權限及殘留資源。

## 驗證界線

單一映像 [Dockerfile.web](../Dockerfile.web) 已在隔離 Docker 網路中使用 PostgreSQL 16、動態 PORT、非 Demo 的管理員登入、首頁、深層網址、靜態檔與健康檢查驗證。CloudFormation 經 cfn-lint，Compose 經 config，安裝腳本經語法檢查。未在目標帳號執行 CloudFormation、Ubuntu 首次啟動、SSH 或實際計費驗證。若之後要供多人從瀏覽器直接連線，還需核准網域、TLS、身分驗證、防火牆、維運監控與異地備份方案。
