# v1 實作檢核

TODO 待辦，IN_PROGRESS 執行中，IMPLEMENTED 已實作待完整驗證，VERIFIED 已完成指定本機驗證，BLOCKED 受外部條件限制。編號 A、B 是功能驗收，C 是介面與測試。各項驗證僅限記載範圍。

|工作|驗收項目|狀態|檔案及驗證證據|
|---|---|---|---|
|S9A · GitHub|唯讀儲存庫快照、Webhook 與重試|VERIFIED|connectors.py, providers.py|
|S9B · GitHub|版本候選、人工關聯與解除|VERIFIED|connectors.py, providers.py|
|S9C · GitHub|雙語介面及本機驗證|VERIFIED|重送、跨租戶、PR 確認及換 SHA，pytest、Chromium|
|S10A · 持續整合|工作流程、工作、成品與執行時間|VERIFIED|ci.py, providers.py|
|S10B · 持續整合|安全報告匯入與指標|VERIFIED|ci.py, providers.py|
|S10C · 持續整合|雙語介面及本機驗證|VERIFIED|CI 失敗與恢復、報告格式及內外範圍，pytest、Chromium|
|S11A · 動態追溯|版本、FR、AC 與證據多對多|VERIFIED|trace.py, exports.py|
|S11B · 動態追溯|缺口偵測與 CSV、Excel|VERIFIED|trace.py, exports.py|
|S11C · 動態追溯|雙語介面及本機驗證|VERIFIED|歷史版、空分母、缺口與匯出，pytest、Chromium|
|S12A · 變更分析|版本差異、靜態證據與來源|VERIFIED|impact.py, knowledge.py|
|S12B · 變更分析|十維分析、權限過濾與混合檢索|VERIFIED|impact.py, knowledge.py|
|S12C · 變更分析|雙語介面及本機驗證|VERIFIED|十維、來源、撤權和版本，pytest、Chromium、pgvector|
|S13A · 測試驗收|測試計畫、套件、案例、執行與缺陷|VERIFIED|quality.py|
|S13B · 測試驗收|複測、真人簽核與發版檢查|VERIFIED|quality.py|
|S13C · 測試驗收|雙語介面及本機驗證|VERIFIED|六類草稿、複測、簽核失效、發版，pytest、Chromium|
|S14A · Salesforce|唯讀 OAuth 與案件增量|VERIFIED|sources.py|
|S14B · Salesforce|去重轉需求與歷史|VERIFIED|sources.py|
|S14C · Salesforce|雙語介面及本機驗證|VERIFIED|CRM 重讀、轉需求、HTTP 替身，pytest、Chromium|
|S15A · Confluence|版本、索引與撤權|VERIFIED|sources.py, knowledge.py|
|S15B · Confluence|問答、衝突、草稿與引用|VERIFIED|sources.py, knowledge.py|
|S15C · Confluence|雙語介面及本機驗證|VERIFIED|雙語檢索、修訂、撤權和私有索引，pytest、Chromium|
|S16A · 會議|Graph 逐字稿與手動匯入|VERIFIED|sources.py, meetings.py|
|S16B · 會議|摘要、行動及需求草稿|VERIFIED|sources.py, meetings.py|
|S16C · 會議|雙語介面及本機驗證|VERIFIED|逐字稿替身、未知值、會議草稿，pytest、Chromium|
|S17A · 風險|風險規則、證據與建議|VERIFIED|risk.py|
|S17B · 風險|RAID、門檻及相依性|VERIFIED|risk.py|
|S17C · 風險|雙語介面及本機驗證|VERIFIED|風險門檻、延遲相依與權限，pytest、Chromium|
|S18A · Copilot|中英文唯讀工具選擇與執行|VERIFIED|copilot.py|
|S18B · Copilot|來源、未知資訊與稽核|VERIFIED|copilot.py|
|S18C · Copilot|雙語介面及本機驗證|VERIFIED|11 工具、參數、模型替身、稽核，pytest、Chromium|
|S19A · 管理報告|篩選、趨勢、下鑽與讀取 API|VERIFIED|reports.py, exports.py|
|S19B · 管理報告|雙語報告與 PDF、Excel|VERIFIED|reports.py, exports.py|
|S19C · 管理報告|雙語介面及本機驗證|VERIFIED|篩選、下鑽、工作簿、PDF，pytest、Chromium|
|S20A · 發行|合成評估、資安與部署範本|VERIFIED|evaluation, infra, docs|
|S20B · 發行|全套回歸、Demo、證據與文件|VERIFIED|evaluation, infra, docs|
|S20C · 發行|雙語介面及本機驗證|VERIFIED|100 筆離線評估、48／12／15、三組 Compose、還原、cfn-lint|
|Live|GitHub、Jira、Salesforce、Confluence、Graph、AI 服務|BLOCKED|Live Verification Pending，未授權實際連線|

|企業 UAT|業務代表簽收、讀屏及實機檢查|TODO|尚待安排|
|正式營運|分散式限流、憑證輪替、完整 ACL、負載驗證|TODO|見後續清單|
|AWS|授權後審查環境與實際部署|BLOCKED|本次限本機模板檢查|

VERIFIED 涵蓋上述本機路徑和離線測試。各 Sprint 共用跨模組元件及 E2E，不代表每個操作均有獨立測試。詳細 [測試報告](V1_TEST_REPORT.md)、[異動檔](V1_CHANGES.md)、[整合狀態](V1_INTEGRATION_STATUS.md)。
