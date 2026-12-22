import type { Data } from "./store";
export type Snapshot = {
  issue_id: string;
  jira_key: string;
  jira_version: number;
  jira_mode: "Live" | "Mock";
  jira_url: string;
  jira_status: string | null;
  jira_summary: string | null;
  jira_category: string | null;
  jira_priority: string | null;
  assignee: string | null;
  resolution: string | null;
  due_date: string | null;
  overdue_days: number;
  risk: string;
  stage: string;
  sync_error: string | null;
  sync_state: string;
  last_synced_at: string | null;
  jira_updated_at: string | null;
  next_sync_at: string | null;
  retry_after: string | null;
};
export type DeliveryDetails = {
  current: Snapshot | null;
  items: Snapshot[];
  runs: Data[];
  history: Data[];
  webhooks: Data[];
  enabled: boolean;
  scheduled: boolean;
  interval: number;
  version: number;
};
export const scenarios = [
  ["normal", "正常開發", "Normal development"],
  ["delayed", "開發延期", "Delayed"],
  ["blocked", "工單受阻", "Blocked"],
  ["testing", "待測試", "Ready for QA"],
  ["done", "工單完成", "Done"],
  ["failure", "同步失敗", "Sync failure"],
  ["duplicate", "重複 Webhook", "Duplicate webhook"],
  ["out_of_order", "亂序 Webhook", "Out-of-order webhook"],
  ["rate_limit", "API 限流", "API rate limit"],
  ["reopened", "重新開啟", "Reopened"],
];
const terms: Record<string, string[]> = {
  ok: ["同步成功", "Synced"],
  failed: ["同步失敗", "Failed"],
  rate_limited: ["已限流", "Rate limited"],
  pending: ["等待同步", "Pending"],
  Low: ["低", "Low"],
  Medium: ["中", "Medium"],
  High: ["高", "High"],
  manual: ["手動同步", "Manual sync"],
  scheduled: ["定期同步", "Scheduled sync"],
  created: ["建單", "Issue created"],
  seed: ["初始資料", "Initial data"],
  reconcile: ["進度對帳", "Reconciliation"],
  retry: ["失敗重試", "Retry"],
  webhook: ["Webhook", "Webhook"],
  processed: ["已處理", "Processed"],
  deferred: ["延後處理", "Deferred"],
  recovered: ["已恢復", "Recovered"],
  stale: ["忽略舊資料", "Ignored stale data"],
  unchanged: ["資料一致", "Unchanged"],
  updated: ["已更新", "Updated"],
  network: ["連線中斷", "Network error"],
  upstream: ["Jira 服務異常", "Jira unavailable"],
  forbidden: ["無權讀取", "Access denied"],
  unauthorized: ["憑證無效", "Authentication failed"],
  not_found: ["找不到工單", "Issue unavailable"],
  project_mismatch: ["專案或工單不符", "Project or issue mismatch"],
  invalid_response: ["回應格式異常", "Invalid response"],
  request_rejected: ["請求被拒", "Request rejected"],
  create: ["建立需求", "Request created"],
  revise: ["修訂原文", "Original revised"],
  analyzing: ["開始 AI 分析", "Analysis started"],
  analysis: ["AI 分析完成", "Analysis completed"],
  "analysis-failed": ["AI 分析失敗", "Analysis failed"],
  edit: ["人工修改", "Human edit"],
  Approved: ["需求核准", "Approved"],
  Rejected: ["需求退回", "Rejected"],
  "jira-submit": ["送出建單", "Jira submission"],
  "Jira Created": ["Jira 建單成功", "Jira created"],
  "Jira Failed": ["Jira 建單失敗", "Jira creation failed"],
  "Jira Unknown": ["Jira 建單待確認", "Unknown Jira result"],
  feedback: ["技術回饋", "Feedback"],
  "verified-absent": ["已確認無工單", "Confirmed absent"],
  "reset-analysis": ["解除分析鎖定", "Analysis reset"],
  summary: ["摘要", "Summary"],
  status: ["狀態", "Status"],
  assignee: ["工程負責人", "Assignee"],
  priority: ["優先順序", "Priority"],
  due_date: ["預定完成日", "Due date"],
  resolution: ["解決結果", "Resolution"],
  category: ["狀態類別", "Status category"],
  key: ["工單編號", "Issue key"],
  url: ["連結", "URL"],
};
export function term(k: string, en: boolean) {
  return terms[k]?.[en ? 1 : 0] || k;
}
export function stamp(raw: string | null, short = false) {
  if (!raw) return "—";
  const d = new Date(raw + "Z");
  if (isNaN(d.valueOf())) return "—";
  const out = d.toLocaleString("sv-SE", {
    dateStyle: "short",
    timeStyle: "short",
  });
  return short ? out.slice(5) : out;
}
export function timeline(events: Data[], changes: Data[]) {
  return [
    ...events.map((x) => ({ ...x, type: "request" }) as Data),
    ...changes.map((x) => ({ ...x, type: "jira" }) as Data),
  ].sort((a, b) => b.created_at.localeCompare(a.created_at));
}
export const deliveryColumns = [
  ["title", "需求", "Requirement"],
  ["number", "需求編號", "ID"],
  ["customer", "客戶", "Customer"],
  ["priority", "優先順序", "Priority"],
  ["status", "審核與建單", "Review & creation"],
  ["owner", "需求負責人", "Owner"],
  ["jira_key", "Jira 工單", "Jira issue"],
  ["jira_status", "開發狀態", "Development"],
  ["assignee", "工程負責人", "Assignee"],
  ["due_date", "預定完成日", "Due date"],
  ["overdue_days", "逾期天數", "Overdue days"],
  ["risk", "風險", "Risk"],
  ["sync_state", "同步狀態", "Sync status"],
  ["last_synced_at", "最後同步", "Last sync"],
  ["created_at", "建立日期", "Created"],
  ["updated_at", "最後更新", "Updated"],
];
export const defaults = [
  "title",
  "jira_key",
  "jira_status",
  "assignee",
  "due_date",
  "risk",
  "sync_state",
];
export function savedColumns(raw: string | null) {
  if (raw)
    try {
      const list = JSON.parse(raw);
      if (Array.isArray(list) && list.includes("title"))
        return deliveryColumns.map((x) => x[0]).filter((x) => list.includes(x));
    } catch {
      /* 只有欄位偏好，無效時恢復預設 */
    }
  return [...defaults];
}
