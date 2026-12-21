export type Snapshot = {
  date: string;
  weekly: { zh: string; en: string };
  records: RecordItem[];
};
export type RecordItem = {
  number: number;
  title: string;
  project: string;
  owner: string;
  late: boolean;
  confirm: boolean;
  progress: boolean;
  accept: boolean;
  risk: string;
  jira: string | null;
  jira_status: string | null;
  status: string;
  due: string | null;
  action: string;
  alerts: string[];
  finished: number;
  units: number;
  uat: string;
  original: string;
  priority: string;
  questions: string[];
  checks: string[];
  risks: { issue: string; mitigation: string }[];
  tasks: {
    title: string;
    owner: string;
    due: string;
    blocked: boolean;
    status: string;
  }[];
  proposal?: string;
  signals?: string[];
  target?: string;
};
export type Metric = "late" | "confirm" | "progress" | "accept";
export function filterRecords(
  records: RecordItem[],
  metric: Metric | "",
  search: string,
) {
  const term = search.trim().toLowerCase();
  return records.filter(
    (x) =>
      (!metric || x[metric]) &&
      (!term ||
        [
          x.title,
          x.project,
          x.owner,
          x.jira,
          x.original,
          english[x.number - 1],
          number(x),
        ]
          .join(" ")
          .toLowerCase()
          .includes(term)),
  );
}
export function number(x: RecordItem) {
  return "REQ-" + String(x.number).padStart(4, "0");
}
export const english = [
  "Department report permissions",
  "Operations report download",
  "Finance export service",
];
export function status(x: RecordItem, en: boolean) {
  if (x.late) return en ? "Overdue" : "已逾期";
  if (x.accept) return en ? "Awaiting acceptance" : "待驗收";
  if (x.confirm) return en ? "Needs clarification" : "待確認";
  return x.progress
    ? en
      ? "In progress"
      : "開發中"
    : en
      ? "To review"
      : "待檢視";
}
export const englishTask: Record<string, string> = {
  驗證跨部門拒絕下載: "Verify cross-department access is denied",
  核對部門與代理名單: "Review department and delegate roster",
};
export const riskNames: Record<string, string[]> = {
  High: ["高風險", "High risk"],
  Medium: ["中風險", "Medium risk"],
  Low: ["低風險", "Low risk"],
};
