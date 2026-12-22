const names: Record<string, string> = {
  project: "專案",
  projects: "專案摘要",
  question: "問題",
  questions: "待確認問題",
  summary: "查詢摘要",
  records: "符合紀錄",
  matches: "符合筆數",
  detail: "說明",
  label: "項目",
  today: "今天",
  title: "標題",
  name: "名稱",
  from: "起日",
  to: "迄日",
  approved: "已核准",
  new: "新增",
  revised: "改版",
  completed_tasks: "期間完成任務",
  completed_examples: "完成項目",
  currently_overdue: "目前逾期",
  awaiting_acceptance: "待驗收",
  high_risk: "高風險專案",
  milestones: "里程碑",
  pending_decisions: "待決策",
  closed_decisions: "期間結案決策",
  sources_to_verify: "待核對來源",
  next: "下一步",
  accepted: "已驗收",
  waiting: "等待驗收",
  finished: "已完成",
  units: "總項數",
  late: "逾期",
  action: "行動",
  priorities: "優先事項",
  risks: "風險清單",
  risk: "風險",
  number: "需求編號",
  reason: "原因",
  source_checks: "來源提醒",
  severity: "嚴重度",
  score: "分數",
  status: "狀態",
  uat: "驗收",
  due: "到期日",
  forecast: "交期預估",
  estimated: "預計完成",
  days: "預估延期天數",
  cycle: "循環相依",
  late_plan: "計畫逾期",
  tasks: "任務",
  finish: "預計完成",
  overdue: "逾期天數",
  blocked: "受阻",
  buffer_days: "緩衝天數",
  depends_on: "前置任務",
  missing_estimates: "待估項目",
  dimensions: "影響範圍",
  dimension: "面向",
  level: "等級",
  verification: "確認狀態",
  version: "版本",
  from_version: "比較版本",
  current: "本版",
  previous: "前版",
  proposal: "變更提案",
  original: "原文",
  requirements: "需求",
  delivery: "交期",
  criteria: "驗收條件",
  fr: "功能",
  ac: "條件",
  criterion: "內容",
  zh: "繁體中文",
  en: "英文",
  steps: "步驟",
  preconditions: "前置條件",
  expected: "預期結果",
};

export function fieldName(key: string, en: boolean) {
  if (!en && names[key]) return names[key];
  return key.replaceAll("_", " ").replace(/^./, (c) => c.toUpperCase());
}

// 顯示快照中的每個值，長文保留換行，模型及客戶文字一律以純文字呈現。
export function previewText(value: unknown, en: boolean): string {
  if (Array.isArray(value))
    return value.map((x) => "• " + previewText(x, en)).join("\n") || "—";
  if (value !== null && typeof value === "object")
    return Object.entries(value)
      .map(([key, v]) => fieldName(key, en) + " · " + previewText(v, en))
      .join("　");
  if (value == null) return "—";
  if (typeof value === "boolean")
    return en ? (value ? "Yes" : "No") : value ? "是" : "否";
  return String(value);
}
