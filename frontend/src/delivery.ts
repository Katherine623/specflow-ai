import { hasInternalTerm, toDate, type Data } from "./store";
import { enumLabel, isEnumValue } from "./enums";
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
  "demo-load": ["載入工作區內容", "Workspace content loaded"],
  "demo-repository": ["連結工作區儲存庫", "Workspace repository connected"],
  "integration-sync": ["整合同步", "Integration sync"],
  "integration-init": ["首次同步外部系統", "Initial integration sync"],
  "integration-reset": ["重設整合資料", "Integration data reset"],
  "analysis-superseded": ["分析已由新版本取代", "Analysis superseded"],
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
  const known = terms[k]?.[en ? 1 : 0];
  if (known) return known;
  if (isEnumValue(k)) return enumLabel(k, en);
  return hasInternalTerm(k) ? (en ? "System event" : "系統事件") : k;
}
// AI 分析失敗的固定代號（Analysis.error）轉為使用者看得懂的原因。
const analysisReasons: Record<string, [string, string]> = {
  provider_timeout: ["AI 服務回應逾時", "The AI service timed out"],
  provider_unavailable: [
    "AI 服務暫時無法使用",
    "The AI service is temporarily unavailable",
  ],
  provider_rate_limited: [
    "AI 服務忙碌中，請稍後再試",
    "The AI service is busy. Try again shortly",
  ],
  provider_rejected: [
    "AI 服務拒絕此要求",
    "The AI service rejected the request",
  ],
  provider_disabled: ["AI 分析尚未啟用", "AI analysis isn't enabled"],
  input_too_long: [
    "需求內容超過分析可處理的長度，請縮短或拆成多筆需求後再分析。",
    "The request is too long to analyze. Shorten it or split it into several requests.",
  ],
  output_incomplete: ["AI 輸出不完整", "The AI output was incomplete"],
  output_refused: [
    "AI 服務拒絕回應此內容",
    "The AI service declined this request",
  ],
  output_schema: [
    "AI 輸出格式不符合規格",
    "The AI output didn't match the expected format",
  ],
  output_invalid_json: [
    "AI 輸出格式不符合規格",
    "The AI output didn't match the expected format",
  ],
  criteria_format: [
    "驗收條件需使用 Given / When / Then 格式",
    "Acceptance criteria must use Given / When / Then",
  ],
  story_format: ["使用者故事格式不正確", "The user story format was invalid"],
  section_missing: ["分析缺少必要段落", "A required section was missing"],
  coverage_incomplete: [
    "分析未涵蓋完整需求內容",
    "The analysis didn't cover the whole request",
  ],
  untraceable_source: [
    "分析引用的內容無法對應原文",
    "A citation didn't match the original text",
  ],
  suggestion_as_fact: [
    "建議內容被標示為原文陳述",
    "A suggestion was labeled as a stated fact",
  ],
  fr_numbering: [
    "功能需求編號不一致",
    "Requirement numbering was inconsistent",
  ],
  invalid_item: ["分析項目格式不正確", "An analysis item was malformed"],
  invalid_review_status: ["審核狀態不正確", "The review status was invalid"],
  risk_fields: ["風險欄位不完整", "Risk details were incomplete"],
  jira_preview: ["Jira 預覽內容不完整", "The Jira preview was incomplete"],
  reserved_label: ["使用了系統保留的標籤", "A reserved label was used"],
  cancelled: ["分析已取消", "The analysis was cancelled"],
  superseded: ["已由較新的分析取代", "Replaced by a newer analysis"],
  unexpected_error: ["發生未預期的錯誤", "An unexpected error occurred"],
};
export function analysisReason(code: unknown, en: boolean) {
  if (typeof code !== "string" || !code) return "";
  const known = analysisReasons[code];
  if (known) return known[en ? 1 : 0];
  return en ? "The analysis couldn't be completed" : "分析未能完成";
}
export function stamp(raw: string | null, short = false) {
  if (!raw) return "—";
  const d = toDate(raw);
  if (!d) return "—";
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
