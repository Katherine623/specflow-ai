# TPM 職缺研究與交付流程改版

2026-12-21 · 本機驗證版

**產品重點是讓負責多案交付的 TPM 能在回報前，指出誰要決定、延誤的後果、可先交付的範圍和仍欠缺的證據。** 主要適用情境為軟體導入、跨系統整合與企業客戶驗收。

## 招募端常見要求

沿用並重算[本專案的 40 份職缺樣本及來源](29a_TPM_Sample.md)，其中台灣 16 份、國際 24 份，每家公司取一筆。涵蓋 Technical Project Manager、Technical Program Manager 和相近的技術交付職位。另查閱 PlayStation、SurveyMonkey 等職缺交叉檢查工作情境，未加進分母。樣本包含硬體、平台與客戶導入，前 30 份檢索含工具名稱，後 10 份未限定品牌。兩批提及 Jira 的筆數分別為 17 與 3。這是職缺文本的人工分類，可能含加分條件和多選工具。職責推導出來的痛點需要訪談確認。刊登狀態會變動，不能把樣本比例外推為市場占有率。

| 樣本提及項目 | 全部 40 份 | 台灣 16 份 | TPM 實際要處理的事 |
|---|---:|---:|---|
| 風險 | 37 | 13 | 找出阻礙和錯過交期的代價 |
| 相依關係 | 29 | 5 | 排定先後順序、找出跨團隊瓶頸 |
| Jira | 20 | 6 | 拆工作、核對狀態、追蹤交付 |
| 敏捷或 Scrum | 19 | 7 | 迭代規劃、協調範圍 |
| Confluence | 13 | 2 | 維護規格、會議決議和變更依據 |
| API | 12 | 6 | 核對系統界面、錯誤處理和測試範圍 |
| CI 或 CI/CD | 9 | 2 | 核對提交、建置、測試和回復條件 |
| SQL | 7 | 5 | 查證進度或上線成效，含部分列出 MS SQL 的職缺 |
| Claude 或 Claude Code | 4 | 1 | 整理文件、協助查詢與分析 |
| Linear、Notion、Excel | 各 3 | 0、2、2 | 排程、協作、試算及追蹤 |
| GitHub、GitLab、Azure DevOps、Smartsheet | 各 2 | 1、1、1、0 | 版本交付、進度與跨部門回報 |

[Appier 的台北 TPM](https://job-boards.greenhouse.io/appier/jobs/8213076)要求能用 SQL 和試算表獨立驗證資料。[全寵家技術專案經理](https://www.yourator.co/companies/familypet/jobs/44265)把 Jira、PRD、成效指標與驗收放在同一個職務。[Ai3](https://www.yourator.co/companies/8d8a33fc/jobs/47376)強調客戶導入的範疇、資源、成本及風險。這些工作支持以交付證據與決策追蹤為主的設計。

[PlayStation 的 TPM 職缺](https://job-boards.greenhouse.io/sonyinteractiveentertainmentglobal/jobs/6237579004)要求把多案優先順序、資源限制與交付影響整理成可決策的方案。[SurveyMonkey](https://jobs.ashbyhq.com/surveymonkey/96dfc05a-4489-4a13-800f-cefe039a8901/)同時重視依賴管理、JQL 和交付指標。[Amazon 台北伺服器專案](https://www.amazon.jobs/en/jobs/10601687/sr-technical-program-manager-aws-generative-ai-ml-servers)還有晶片、韌體和長交期物料等問題。SpecFlow 不能取代硬體物料管理或試產系統。

## 已有能力、這次補強和剩餘限制

| 日常問題 | 可使用的操作 | 邊界 |
|---|---|---|
| 客戶修改需求後，之前的測試還有效嗎 | 需求版本、變更影響、驗收條件、SIT、UAT 和 CI 可逐項回查 | 真實模型品質與客戶正式簽收仍要驗證 |
| 同一人被兩案同時排入交付 | 總覽及專案清單的「跨案交期重疊」列出工作、原訂日、預估日和專案連結 | 同組織、同成員 ID、同週且至少兩個專案。週一至週日，涵蓋本週、下週。排除已完成、未排日期、暫停和結案。優先使用預估日。未計工時、假期或外部排班 |
| 拖延時沒有人做決定 | 在「風險與決策」提出 2 至 4 個不同方案、決策人、期限及逾期影響。由指定人選擇方案並寫理由，保留紀錄及稽核 | 只限 PM 或管理員提出與受派。提出人或管理員可附理由撤回。其他成員可讀。決策不會代替需求核准、排程修改或 UAT |
| 週報引用舊工單 | 已關聯 Jira 與 GitHub 的失敗或超過 24 小時未更新資料會提示核對，連回原始頁面。中英文週報分開列目前待決策和指定期間的結果 | 不自動寫回外部工具。未連結資料仍由發布檢查揭露。指定一個專案時，不帶其他專案的工作明細 |
| 主管問可否分批交付 | 「發布準備」勾選本批需求，顯示未納入筆數、共用工作、外部前置任務及未通過項目 | 同一專案至少兩筆需求才顯示。試算沿用現行版本所有驗收證據，正式發布仍需整案檢查。未建模的跨系統依賴須人工確認 |
| 模型被中斷仍產生似乎完整的分析 | 依 [AWS Bedrock 工具回應格式](https://docs.aws.amazon.com/bedrock/latest/userguide/tool-use-client-side.html)檢查結束狀態、訊息角色、單一指定工具及輸入結構，異常時拒收 | 本輪只驗證離線資料。沒有調用付費模型、啟用雲端推論或把資料傳給模型 |

## 與其他方案如何分工

| 參考產品 | 對方已有能力 | 採用 SpecFlow 的理由與取捨 |
|---|---|---|
| [Jira Plans](https://support.atlassian.com/jira-software-cloud/docs/what-is-advanced-roadmaps) | 跨團隊排程、相依、容量與速度 | 沿用 Jira 做開發排程。SpecFlow 集中查看客戶承諾、待決策、驗收與證據缺口。需實測連線和重複輸入成本 |
| [Asana Workload](https://help.asana.com/s/article/portfolio-workload-and-universal-workload) | 跨專案的任務量與投入量 | 需要工時與負荷規劃時優先評估原生工作量工具。此版僅提示交期重疊，接續可追到工程交付與決策 |
| [Azure DevOps](https://learn.microsoft.com/en-us/azure/devops/cross-service/end-to-end-traceability) | 需求、提交、建置、測試和缺陷追溯 | 全用 Azure DevOps 的團隊可先採原生能力。SpecFlow 聚焦 Jira、GitHub 與客戶驗收並存的工作情境，未接管部署 |
| [Linear](https://linear.app/docs/project-dependencies) | 跨案相依與衝突提示 | SpecFlow 聚焦同一位負責人撞期後的協調、方案、決策與中英文回報。現有任務依賴仍限同案 |

差異在預設流程的組合。能否節省時間、降低漏報率，仍需同資料與同任務的實際比較。

## 三分鐘操作

[總覽](screenshots/coordination/overview.png) · [手機跨案提醒](screenshots/coordination/mobile.png) · [決策人與選項](screenshots/coordination/decision.png) · [手機選擇方案](screenshots/coordination/options.png) · [發布試算](screenshots/coordination/batch.png)。畫面均來自獨立本機範例，沒有使用真實客戶資料。

1. 在本機獨立範例的工作總覽展開「跨案交期重疊」，從 Eric 的本週工作核對兩個專案。點工作標題回任務，點專案名稱進入決策頁。
2. 在「Enterprise SSO Integration」的「風險與決策」查看外部協作者是否同批上線。可由指定的決策人選方案並填理由。若要保留未處理狀態供下一次展示，先取消即可。
3. 在「發布準備」選一筆需求按「檢查本批需求」，核對共用工作與驗收缺口。回總覽產生中英文週報，對照待決策與已決定的內容。

## 下一步驗證

- 經授權後在隔離的 Jira 和 GitHub App 沙箱選同一需求，核對工單、提交、CI 重跑、失敗恢復、權限撤銷與驗收。先量測同步漏失和重複輸入。
- 用去識別化的歷史需求比較 Bedrock 與人工審查，記錄漏掉的關鍵問題、重寫比例、耗時和費用。付費及資料外傳須另獲授權。
- 邀請 TPM 用相同資料完成一次交期協調與週報，比較準備時間及漏報。若工作量誤報頻繁，再補人力行事曆。若分批交付是常態，再加入正式批次、不可變版本及分批簽核。
- 上線後採用率、錯誤率、合約成本及供應鏈排程仍在產品範圍之外。
