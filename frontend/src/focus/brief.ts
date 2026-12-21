import type { Data } from "../store";
import { label } from "../rc/shared";
export const actions: Record<string, [string, string]> = {
  blocked: ["排除阻礙", "Resolve blocker"],
  late: ["確認新交期", "Review deadline"],
  clarify: ["確認客戶需求", "Clarify request"],
  review: ["審核需求", "Review request"],
  accept: ["安排驗收", "Plan acceptance"],
  retest: ["確認驗收缺口", "Check acceptance gaps"],
  risk: ["處理風險", "Review risk"],
  sync: ["檢查同步", "Check sync"],
  develop: ["追蹤進度", "Follow up"],
  task: ["更新任務", "Update task"],
  scope: ["檢視需求", "Check scope"],
  plan: ["安排開發", "Plan work"],
  complete: ["查看驗收紀錄", "View acceptance"],
};
export const act = (k: string, en: boolean) => actions[k]?.[Number(en)] || k;
export function reason(x: Data, en: boolean) {
  if (x.blocked) return en ? "Work is blocked" : "開發受阻";
  if (x.late) return en ? "Past due" : "已超過截止日";
  if (x.risk === "High" && x.reason) return label(x.reason, en);
  if (x.today) return en ? "Due today" : "今天到期";
  if (x.accept) return en ? "Acceptance is still open" : "尚未通過人工驗收";
  if (x.confirm)
    return x.action === "clarify"
      ? en
        ? "Questions still open"
        : "客戶問題尚未確認"
      : en
        ? "Decision needed"
        : "等待審核決定";
  if (x.progress) return en ? "In progress" : "開發中";
  return x.reason ? label(x.reason, en) : en ? "Open item" : "待處理";
}
export function focusItems(items: Data[]) {
  return items.filter(
    (x) =>
      x.action !== "complete" &&
      (x.late ||
        x.today ||
        x.blocked ||
        x.risk === "High" ||
        x.confirm ||
        x.accept ||
        (x.mine && x.action === "task" && !x.due)),
  );
}
export function progress(x: Data) {
  return x.units ? Math.round((x.finished * 100) / x.units) : null;
}
export const projectLink = (name: string) => ({
  path: "/projects",
  query: { project: name },
});

export const alertNames: Record<string, string[]> = {
  dependency: [
    "前置工作尚未完成，請先找負責人解除阻礙",
    "Complete prerequisites with the owner",
  ],
  soon: ["三天內到期，請確認交付安排", "Due within three days. Check handoff."],
  owner: ["工單缺少負責人，請指派工程師", "Assign the unowned issue"],
  inactive: [
    "超過七天未更新需求，請確認目前範圍",
    "No request update for seven days. Check scope.",
  ],
  outdated: [
    "同步已逾一天或尚無資料，請更新進度",
    "Missing or old sync. Refresh status.",
  ],
  waiting: [
    "待確認需求或審核，請核對未決事項",
    "Resolve open questions or review",
  ],
  changed: ["需求變更，請重新核對驗收條件", "Scope changed. Recheck criteria."],
  late: [
    "工作逾期，請確認新交期與受影響里程碑",
    "Past due. Review dates and milestones.",
  ],
  blocked: ["工作受阻，請確認阻礙原因", "Identify the blocker"],
  sync: ["目前無法取得最新進度", "Latest progress unavailable"],
  accept: [
    "尚未完成驗收，請逐條核對",
    "Acceptance outstanding. Review each criterion.",
  ],
};
