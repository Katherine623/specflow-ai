# 三分鐘展示腳本

## 事前準備

- **本機**：執行 `docker compose up --build`，開啟[登入頁](http://localhost:5173/login)，展開「選擇帳號登入」，選 **Meridian Works · Alex Chen（PM）**。
- **AWS 私人站**：擁有者登入後選「進入工作區」。若只想呈現固定畫面，改選「開始展示」（見文末）。
- **重設故事線**：展示前用同一工作區的管理員帳號（本機為 Meridian Works · Noah Lee）到「整合中心」按「重設整合資料」。四個系統會重新同步一次，最新動態出現新客訴、規格頁第 1 版、Jira 交期延誤與 CI 失敗，首頁「外部動態」也不會是空白。每次展示前做一次即可重複使用；工作區第一次開啟時也會自動同步一次。
- **如實說明**：介面以正式系統的用語呈現。Salesforce、Confluence、Jira、GitHub 的資料都由 SpecFlow 內建連線產生，公司、人員與案件都是虛構情境。被問到時請如實說明，不要宣稱已串接真實系統、已有客戶使用或已通過正式 UAT。
- 分享螢幕時只分享這個分頁。

## 三分鐘流程

| 時間 | 操作 | 中文講稿 | English narration |
|---|---|---|---|
| 0–25 秒 | 工作總覽：看「已逾期」和「今日重點」，點「驗證離職帳號停權」 | 我先跟 Eric 確認延誤原因和新交期，避免卡住後面的工作。 | I start by checking the delay with Eric so it doesn't block the next step. |
| 25–60 秒 | 首頁「外部動態」→「整合中心」→ 最新動態的 Salesforce 新客訴「代理主管下載報表」→「轉成需求」→「AI 分析需求」 | 外部系統的變化已經同步進來。客戶在 Salesforce 提出代理主管要下載報表，我直接轉成需求，系統列出待確認問題和驗收條件。 | Updates from other systems are already synced. A customer case arrived in Salesforce; I turn it into a requirement and get clarification questions and acceptance criteria. |
| 60–95 秒 | 回到整合中心 → Confluence「立即同步」→ 規格更新為第 2 版（代理期限三天改為七天）→「檢查相關需求」→「查看完整規格」→「分析需求變更」 | 規格把代理期限從三天改成七天，我馬上知道哪些需求和驗收條件要重新確認。 | The spec extended delegation from three to seven days, so I immediately see which requirements and checks need another look. |
| 95–130 秒 | 最新動態的 Jira 交期延誤 →「查看交付狀態」，再回工作總覽看「已逾期」已包含這張工單 | Jira 延誤會自動反映到總覽、風險和報表，每個畫面的數字都一致。 | The Jira delay flows into the overview, risks and reports, with the same numbers everywhere. |
| 130–155 秒 | 最新動態的 GitHub CI 失敗 →「查看發版準備」 | 工單完成不等於可以發布。CI 沒過或客戶還沒簽核，發版檢查都會擋下來。 | Done in Jira doesn't mean releasable. Failed CI or missing sign-off blocks the release check. |
| 155–180 秒 | 回工作總覽 →「產生週報」→ 選「中英並列」→ 核對後下載 | 最後把進度、阻礙和需要決策的事整理給團隊。 | Finally, I share progress, blockers and decisions with the team. |

時間是排練建議，尚未實測真人展示時間。

## AWS 私人站的「開始展示」

擁有者登入後選「開始展示」，只會呈現固定的唯讀快照，不會改動工作區資料。依序點逾期項目、變更影響、待驗收項目和中英文週報，展示完按「結束展示」。需要實際操作時，請改選「進入工作區」並照上表進行。
