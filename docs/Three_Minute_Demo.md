# 三分鐘展示腳本

## 本機企業工作區

先開啟[工作總覽](http://127.0.0.1:5188/)，確認右上角有「範例資料」。以下為第一次啟動的虛構情境，依實際操作進度調整。若要分享螢幕，只分享此分頁，事前確認沒有真實資料。

| 時間 | 操作 | 可以說的話 |
|---|---|---|
| 0–30 秒 | 讀摘要，點「已逾期」，開啟「驗證離職帳號停權」 | 我要先跟 Eric 確認延誤原因和新的交期，以免卡住下一步。 |
| 30–75 秒 | 從「專案追蹤」選 Regional Reporting Platform，在「總覽」查看決議及需求，打開「部門報表下載權限」 | 今天要請客戶確認代理主管能下載哪些報表。 |
| 75–110 秒 | 看需求四個問題，展開「查看完整規格」，開啟變更影響與歷史 | 先確定需求和驗收方式，再判斷七天代理權限該不該在這次交付。 |
| 110–150 秒 | 開啟 Customer Portal Upgrade，依序檢查「交付」和「驗收」 | 工作已完成，但客戶還沒整體簽核。下一步是約驗收時間。 |
| 150–180 秒 | 回總覽按「產生週報」，選「中英並列」，核對後下載 | 把進度、阻礙與需要決策的事情整理給團隊。 |

## 既有報表權限案例與雲端站

以下 AWS 步驟適用於已部署的舊版。本機新版的選單位置見[工作區說明](Workday_UX.md)。

AWS 站請先依[擁有者登入說明](27_AWS_Serverless.md#登入與現場展示)操作。分享畫面前選「開始展示」即可只呈現範例。依序點選逾期項目、變更影響、待驗收項目和中英文週報，展示完畢按「結束展示」。若需要按下表編輯與儲存，請改選「進入工作區」，事先確認可以分享畫面中的資料。

用畫面右上角的語言按鈕切換介面。範例客戶原文維持原語言。本機新版由右上角頭像 →「管理範例資料」→「開啟報表權限案例」進入。另一次演練可選「建立範例副本」。進入需求後按「查看完整規格」即可分析變更。時間為排練建議，未測量真人展示時間。

| 建議時間 | 實際操作 | 中文講稿 | English narration |
|---|---|---|---|
| 0–20 秒 | 看總覽，載入「跨國企業報表權限管理」 | 今天有一項名單核對逾期，後續權限驗證也被擋住。 | A delayed roster check is blocking access verification. |
| 20–40 秒 | 看需求四區，按產生客戶追問，關閉草稿 | 客戶只允許主管下載自己部門的報表。代理主管的權限還不清楚。 | Managers can download their own department’s reports. We still need the delegation rules. |
| 40–75 秒 | 分析需求變更 → 帶入七天代理情境 → 比較影響 | 客戶補充代理主管也能下載，只有七天。需要重驗跨部門存取和到期日界線。 | Delegates now get seven days. We must verify departmental boundaries and expiry. |
| 75–100 秒 | 選擇方案，填入「先核對名單與到期規則」，勾選一併加入草稿，保存並建立新版本，按 AI 分析 | 我保存了決策，也保留原需求。新版要重新審核。 | The decision is recorded. The earlier request is preserved, and the revision requires review. |
| 100–120 秒 | 核准需求並確認，再預覽及確認建立 Jira 議題 | 我分別確認需求及建單，兩步都需要人決定。 | Approval and ticket creation are separate human decisions. |
| 120–150 秒 | 專案追蹤 → 展開專案，先完成核對名單，再完成跨部門驗證，點模擬開發完成 | 前置工作未結束會擋住下一項。開發完成後仍然要驗收。 | Work is ordered by prerequisites. Development completion still requires acceptance. |
| 150–165 秒 | 展開驗收清單，逐條輸入證據後標通過，或填退回原因並儲存 | 我可以記錄通過、退回或重驗，正式簽核走獨立流程。 | Each check has evidence and an owner. Formal sign-off remains separate. |
| 165–180 秒 | AI 助手 → 產生中英文週報 → 中英並列 → 編輯或列印 | 週報分開呈現期間活動與目前狀態，核對後再分享。 | The bilingual draft separates activity during the period from current status. |

若展示時間有限，示範一條退回與重驗，其餘保持待驗收，勿宣稱已通過正式 UAT。所有 Jira 與模型行為均在示範模式，未寄送郵件。
