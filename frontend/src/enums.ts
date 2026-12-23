// 後端與外部系統的列舉值（狀態、等級、優先順序、類別）統一在這裡轉成顯示文字。
// 第二個值省略時，英文介面沿用原值；查無對應時一律顯示原值。
const pairs: Record<string, [string, string?]> = {
  // 風險等級、可能性與影響
  Critical: ["極高"],
  High: ["高"],
  Medium: ["中"],
  Low: ["低"],
  Highest: ["最高"],
  Lowest: ["最低"],
  urgent: ["緊急", "Urgent"],
  // 需求狀態
  Draft: ["草稿"],
  Analyzing: ["分析中"],
  "Pending Clarification": ["待釐清"],
  "Pending Review": ["待審核"],
  Approved: ["已核准"],
  Rejected: ["已退回"],
  "Jira Creating": ["建單中"],
  "Jira Created": ["已建單"],
  "Jira Failed": ["建單失敗"],
  "Jira Unknown": ["建單待確認"],
  Historical: ["歷史版本"],
  // 需求優先順序（MoSCoW）與待釐清問題的重要性
  "Must Have": ["必要"],
  "Should Have": ["應有"],
  "Could Have": ["可有"],
  "Won't Have This Release": ["本次不納入"],
  Unassigned: ["未指定"],
  Blocking: ["必要", "Required"],
  Important: ["重要"],
  Optional: ["選填"],
  // 一般流程、測試、驗收與 RAID 狀態
  Pending: ["待處理"],
  Passed: ["通過"],
  Failed: ["未通過"],
  Open: ["未結"],
  Closed: ["已結案"],
  Monitoring: ["監控中"],
  Stale: ["已過期"],
  "Not Started": ["未開始"],
  "Not Run": ["未執行"],
  Skipped: ["略過"],
  "Retest Required": ["需重測"],
  Accepted: ["已接受"],
  Resolved: ["已解決"],
  Cancelled: ["已取消"],
  Canceled: ["已取消"],
  // Jira 常見狀態與工單類型
  Backlog: ["待辦清單"],
  "To Do": ["待處理"],
  "Selected for Development": ["已排入開發"],
  "In Progress": ["進行中"],
  "In Review": ["審查中"],
  "Code Review": ["程式審查"],
  Testing: ["測試中"],
  "In Testing": ["測試中"],
  "In QA": ["測試中"],
  "Ready for QA": ["待測試"],
  "Ready for Test": ["待測試"],
  Reopened: ["重新開啟"],
  Blocked: ["受阻"],
  "On Hold": ["暫停"],
  Done: ["已完成"],
  Fixed: ["已修正"],
  "Won't Do": ["不處理"],
  "Won't Fix": ["不修正"],
  Duplicate: ["重複"],
  "Cannot Reproduce": ["無法重現"],
  Unresolved: ["未解決"],
  Story: ["故事"],
  Task: ["任務"],
  Bug: ["錯誤"],
  Epic: ["長篇故事"],
  "Sub-task": ["子任務"],
  Subtask: ["子任務"],
  // 客戶案件（Salesforce）
  New: ["新案件"],
  Working: ["處理中"],
  Escalated: ["已升級"],
  // RAID 類別
  Risk: ["風險"],
  Assumption: ["假設"],
  Issue: ["問題"],
  Dependency: ["相依"],
  // 追溯證據的判定
  Confirmed: ["已確認"],
  Inferred: ["推論"],
  Proposed: ["建議"],
  Suggested: ["候選"],
  Explicit: ["手動指定"],
  Unknown: ["待確認"],
  explicit: ["原文陳述", "Explicit"],
  inferred: ["推論", "Inferred"],
  proposed: ["建議", "Proposed"],
  unknown: ["待確認", "Unknown"],
  // 需求來源
  Email: ["電子郵件"],
  Meeting: ["會議"],
  "Customer Feedback": ["客戶回饋"],
  "Internal Request": ["內部需求"],
  "Support Ticket": ["客服工單"],
  // 知識庫文件類型
  Specification: ["規格文件"],
  Architecture: ["架構文件"],
  History: ["歷史紀錄"],
  Notes: ["筆記"],
  Code: ["程式碼"],
  Diff: ["程式差異"],
  "Confluence draft": ["Confluence 草稿"],
  // 影響範圍
  Business: ["業務"],
  Frontend: ["前端"],
  Backend: ["後端"],
  Database: ["資料庫"],
  Security: ["安全"],
  Integration: ["整合"],
  Schedule: ["時程"],
  // 測試案例類型
  normal: ["正常", "Normal"],
  exception: ["異常", "Exception"],
  permission: ["權限", "Permission"],
  boundary: ["邊界", "Boundary"],
  validation: ["資料驗證", "Validation"],
  integration: ["整合", "Integration"],
  // 任務、測試、PR 與 CI 的小寫狀態代碼
  todo: ["待開始", "To do"],
  doing: ["進行中", "In progress"],
  progress: ["進行中", "In progress"],
  in_progress: ["進行中", "In progress"],
  testing: ["測試中", "Testing"],
  blocked: ["受阻", "Blocked"],
  done: ["已完成", "Done"],
  pending: ["待處理", "Pending"],
  passed: ["通過", "Passed"],
  failed: ["未通過", "Failed"],
  retest: ["待重測", "Retest"],
  open: ["開啟中", "Open"],
  closed: ["已關閉", "Closed"],
  merged: ["已合併", "Merged"],
  draft: ["草稿", "Draft"],
  approved: ["已核准", "Approved"],
  changes_requested: ["需修改", "Changes requested"],
  commented: ["已留言", "Commented"],
  dismissed: ["已撤銷", "Dismissed"],
  success: ["成功", "Success"],
  failure: ["失敗", "Failure"],
  cancelled: ["已取消", "Cancelled"],
  skipped: ["略過", "Skipped"],
  queued: ["排隊中", "Queued"],
  running: ["執行中", "Running"],
  completed: ["已完成", "Completed"],
  timed_out: ["逾時", "Timed out"],
  action_required: ["需處理", "Action required"],
  planned: ["規劃中", "Planned"],
  active: ["進行中", "Active"],
  paused: ["已暫停", "Paused"],
  sit: ["SIT"],
  uat: ["UAT"],
};
// 稽核紀錄的操作代碼；只比對完全相同的代碼，避免一般標題被誤譯。
const actions: Record<string, [string, string?]> = {
  "acceptance-mark": ["逐條驗收", "Acceptance check recorded"],
  "bedrock-request": ["送出 Bedrock 分析", "Bedrock request sent"],
  "bedrock-result": ["Bedrock 分析完成", "Bedrock result received"],
  "bedrock-failed": ["Bedrock 分析失敗", "Bedrock request failed"],
  "change-decision": ["變更決策", "Change decision"],
  "connection-test": ["連線測試", "Connection test"],
  copilot: ["AI 助手提問", "Assistant question"],
  "crm-import": ["匯入客戶案件", "Customer cases imported"],
  "crm-sync": ["同步客戶案件", "Customer cases synced"],
  "document-index": ["文件建立索引", "Document indexed"],
  "document-revoke": ["撤銷文件", "Document revoked"],
  "impact-verified": ["確認變更影響", "Change impact verified"],
  invite: ["邀請成員", "Member invited"],
  "invite-reissued": ["重新產生邀請碼", "Invitation reissued"],
  "invitation-activated": ["啟用邀請", "Invitation activated"],
  "link-explicit": ["手動關聯", "Link added"],
  "link-confirmed": ["確認關聯", "Link confirmed"],
  "link-rejected": ["拒絕關聯", "Link rejected"],
  "meeting-draft": ["產生會議紀錄草稿", "Meeting draft created"],
  "meeting-import": ["匯入會議紀錄", "Meeting imported"],
  "meeting-task": ["會議待辦轉為任務", "Meeting action added as task"],
  "member-disabled": ["停用成員", "Member disabled"],
  "raid-update": ["更新 RAID", "RAID updated"],
  "release-recorded": ["記錄發布", "Release recorded"],
  "repo-connect": ["連結儲存庫", "Repository connected"],
  "repo-enabled": ["啟用儲存庫", "Repository enabled"],
  "repo-sync": ["同步儲存庫", "Repository synced"],
  "report-import": ["匯入測試報告", "Test report imported"],
  "request-project-decision": ["專案決策", "Project decision"],
  "retest-request": ["要求複測", "Retest requested"],
  "risk-settings": ["更新風險門檻", "Risk limits updated"],
  role: ["變更角色", "Role changed"],
  settings: ["更新設定", "Settings updated"],
  "sign-SIT": ["SIT 簽核", "SIT sign-off"],
  "sign-UAT": ["UAT 簽核", "UAT sign-off"],
  "task-updated": ["更新任務", "Task updated"],
  "test-confirm": ["確認測試計畫", "Test plan confirmed"],
  "test-draft": ["產生測試草稿", "Test draft created"],
  "test-run": ["記錄測試執行", "Test run recorded"],
  "token-login": ["以登入金鑰登入", "Signed in with access key"],
  "update-project": ["更新專案", "Project updated"],
  "wiki-import": ["匯入 Confluence 頁面", "Confluence page imported"],
  "workspace-created": ["建立工作區", "Workspace created"],
  "workspace-initialized": ["初始化工作區", "Workspace initialized"],
  "workspace-login": ["登入工作區", "Signed in to workspace"],
};

const normalize = (value: string) =>
  value
    .trim()
    .toLowerCase()
    .replace(/[\s_-]+/g, " ");
// 大小寫或分隔符號不同的狀態值（例如 IN_PROGRESS、in progress）也能對應。
const loose = new Map<string, string>();
for (const key of Object.keys(pairs))
  if (!loose.has(normalize(key))) loose.set(normalize(key), key);

// 回傳 [標準值, 顯示文字]；查無對應時回傳 undefined。
function find(value: unknown): [string, [string, string?]] | undefined {
  if (typeof value !== "string" || !value.trim()) return undefined;
  if (Object.hasOwn(actions, value)) return [value, actions[value]];
  if (Object.hasOwn(pairs, value)) return [value, pairs[value]];
  const key = loose.get(normalize(value));
  return key === undefined ? undefined : [key, pairs[key]];
}

export function isEnumValue(value: unknown) {
  return find(value) !== undefined;
}

export function enumLabel(value: unknown, en: boolean): string {
  if (value == null) return "";
  const found = find(value);
  if (!found) return String(value);
  const [key, [zh, english]] = found;
  return en ? english || key : zh;
}
