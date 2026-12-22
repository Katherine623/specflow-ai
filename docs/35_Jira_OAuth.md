# Jira Cloud 自動換發授權

這個選項供單一 Windows 使用者執行的本機後端使用。預設仍為 Mock，既有 Jira API Token 設定可繼續使用。Windows 密鑰檔無法直接移到 Linux 容器或 Lambda，這個分支不會替 AWS 設定授權。

## 首次連線

1. 在 [Atlassian 開發者後台](https://developer.atlassian.com/console/myapps/) 設定專用 OAuth 2.0 App。選 Resource-level，只選要使用的站台。回呼設為 `http://127.0.0.1:5962/jira/callback`。Jira API 使用 `read:jira-work`、`read:jira-user`、`write:jira-work`。程式會要求 `offline_access` 以便換發。Atlassian 授權範圍是站台，SpecFlow AI 在後端另限制專案及可使用的 API。
2. 在 Git 忽略的本機環境設定下表欄位。請保留既有登入與組織限制，使用核准的測試站台和既有工單驗證。請勿將實際值寫入原始碼或文件。
3. 以執行後端的 Windows 帳號，在 `backend` 目錄與 Python 虛擬環境執行 `python -m app.jira_connect --configure`。若隔離版授權頁正在使用 5962 連接埠，請勿同時啟動。輸入 App 的 Client ID，並在遮蔽提示輸入 Client secret。瀏覽器會開啟 Atlassian，請核對權限和站台再接受。回呼只在本機接收，授權流程有效 15 分鐘。
4. 程式會核對帳號、站台、專案、工單及權限，實際換發並再次驗證成功後保存新授權。啟動後端後，可用 `python -m app.jira_probe --live --key QA-1` 進行唯讀檢查。請將 QA-1 換為指定專案的工單。若後續授權失效，重新執行 `python -m app.jira_connect`。

| 環境變數 | 用途 |
|---|---|
| `DEMO_LOGIN=false`、`LIVE_ORG` | 只允許指定的非示範組織 |
| `JIRA_MODE=live`、`JIRA_AUTH_MODE=oauth` | 啟用 OAuth，失效時不自動改用原 API Token |
| `JIRA_BASE_URL`、`JIRA_CLOUD_ID` | Jira 站台根網址與站台識別碼 |
| `JIRA_PROJECT_KEY`、`JIRA_PROJECT_ID` | 專案代碼及數字識別碼 |
| `JIRA_ACCOUNT_ID`、`JIRA_VERIFY_ISSUE` | 已授權的帳號識別碼及供核對的工單編號 |
| `JIRA_READ_ENABLED=true`、`JIRA_WORKER_ENABLED=true` | 背景讀取與到期前換發 |

## 日常維護

授權以 Windows DPAPI 加密，存放在目前使用者的 `%LOCALAPPDATA%\SpecFlowAI\JiraOAuth`。每個 Windows 使用者設定一組連線。請勿將密鑰檔、回呼網址中的授權碼或其他執行資料放進版本控制。工作站關機時排程會暫停。

背景服務在存取權杖剩餘 5 分鐘時嘗試換發。多個請求透過鎖共用換發結果，暫時失敗時會延後重試。讀取遇到 401 最多重新驗證一次，建單不自動重送。若結果不明，請先在需求頁對帳。簽核和建單仍需分別確認。

參閱 [Atlassian OAuth 2.0 說明](https://developer.atlassian.com/cloud/jira/platform/oauth-2-3lo-apps/)。
