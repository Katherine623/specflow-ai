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
function riskWeight(x: Data) {
  return (
    (x.blocked ? 100 : 0) +
    (x.late ? 80 : 0) +
    (x.risk === "High" ? 60 : x.risk === "Medium" ? 30 : 0) +
    (Array.isArray(x.alerts) ? x.alerts.length * 5 : 0) +
    (x.confirm ? 8 : 0) +
    (x.accept ? 5 : 0)
  );
}
export function riskItems(items: Data[]) {
  return items
    .filter(
      (x) =>
        !x.done &&
        (x.risk === "High" ||
          x.blocked ||
          x.late ||
          x.confirm ||
          x.accept ||
          (Array.isArray(x.alerts) && x.alerts.length > 0)),
    )
    .sort((a, b) => riskWeight(b) - riskWeight(a))
    .slice(0, 3);
}
function projectRiskWeight(x: Data) {
  return (
    (x.risk === "High" ? 100 : x.risk === "Medium" ? 50 : 0) +
    (x.reason === "blocked" ? 80 : 0) +
    (x.late ? 40 : 0) +
    (x.waiting ? 20 : 0) +
    (x.reason ? 10 : 0)
  );
}
export function riskProjects(projects: Data[]) {
  return projects
    .filter(
      (x) =>
        x.risk === "High" ||
        x.risk === "Medium" ||
        x.late ||
        x.waiting > 0 ||
        x.reason,
    )
    .sort((a, b) => projectRiskWeight(b) - projectRiskWeight(a))
    .slice(0, 3);
}
export function projectRiskReason(x: Data, en: boolean) {
  if (x.late) return en ? "Project or milestone is overdue." : "專案或里程碑已逾期。";
  if (x.reason === "owner")
    return en ? "A delivery owner has not been assigned." : "交付工作尚未指派負責人。";
  if (x.waiting)
    return en ? "Acceptance or review is still open." : "驗收或審核仍未完成。";
  if (x.reason === "blocked")
    return en ? "A delivery task is blocked." : "專案中有工作受到阻礙。";
  if (x.change)
    return en ? "A recent scope change needs a decision." : "最近有範圍變更需要做決策。";
  return en ? "Review the project signals before the next checkpoint." : "請在下一個檢查點前核對專案狀態。";
}
export function projectRiskImpact(x: Data, en: boolean) {
  if (x.late)
    return en ? "The committed date or next milestone may be affected." : "已承諾的交期或下一個里程碑可能受到影響。";
  if (x.waiting)
    return en ? "The project cannot be considered ready until the open checks are closed." : "未完成確認前，不能把專案視為可以交付。";
  if (x.reason === "blocked")
    return en ? "Downstream work may wait for the blocker." : "後續工作可能必須等待阻礙排除。";
  return en ? "Open the project to confirm the owner and next action." : "請進入專案確認負責人和下一步。";
}
export function readinessChecks(project: Data, records: Data[], en: boolean) {
  const scope =
    records.length > 0 &&
    records.every(
      (x) => !["Draft", "Pending Clarification", "Pending Review"].includes(x.status),
    );
  const development = project.units > 0 && project.finished >= project.units;
  const ci =
    records.length > 0 &&
    records.every(
      (x) => (Array.isArray(x.ci) && x.ci.length > 0) || x.stage === "done",
    );
  const acceptance = project.total > 0 && project.accepted >= project.total;
  const owner = Boolean(project.owner_id || project.owners?.length);
  const changeReview = records.every(
    (x) => !Array.isArray(x.alerts) || !x.alerts.includes("changed"),
  );
  const rollback = Boolean(project.rollback_confirmed);
  return [
    {
      key: "scope",
      ready: scope,
      label: en ? "Scope confirmed" : "需求範圍已確認",
      detail: scope ? (en ? "Approved" : "需求已核准") : en ? "Review open requests" : "仍有需求待確認",
    },
    {
      key: "development",
      ready: development,
      label: en ? "Development complete" : "開發完成",
      detail: development ? (en ? "All planned work is done" : "已完成排程工作") : en ? "Open work remains" : "仍有工作未完成",
    },
    {
      key: "ci",
      ready: ci,
      label: en ? "CI evidence available" : "CI 證據已確認",
      detail: ci ? (en ? "Checks are linked" : "已連結 CI 結果") : en ? "Link a successful check" : "請確認成功的 CI 結果",
    },
    {
      key: "acceptance",
      ready: acceptance,
      label: en ? "Acceptance complete" : "驗收完成",
      detail: acceptance ? (en ? "All linked requests accepted" : "所有關聯需求已驗收") : en ? "UAT remains open" : "仍有 UAT 未完成",
    },
    {
      key: "owner",
      ready: owner,
      label: en ? "Release owner assigned" : "Release 負責人已指派",
      detail: owner ? (en ? "Owner is visible" : "已設定負責人") : en ? "Assign an owner" : "請指派負責人",
    },
    {
      key: "change",
      ready: changeReview,
      label: en ? "Changes rechecked" : "需求變更已重驗",
      detail: changeReview ? (en ? "No open recheck" : "沒有待重驗變更") : en ? "Recheck affected evidence" : "請重新核對受影響證據",
    },
    {
      key: "rollback",
      ready: rollback,
      label: en ? "Rollback plan confirmed" : "Rollback 方案已確認",
      detail: rollback
        ? en
          ? "Plan is recorded"
          : "已記錄方案"
        : en
          ? "Confirm before release"
          : "發布前需要人工確認",
    },
  ];
}
export function riskImpact(x: Data, en: boolean) {
  if (x.blocked)
    return en
      ? "Downstream work cannot proceed until the blocker is resolved."
      : "後續工作無法繼續，必須先解除阻礙。";
  if (x.late)
    return en
      ? "The delay may affect the next milestone or committed date."
      : "目前延遲可能影響下一個里程碑或已承諾的交期。";
  if (x.accept)
    return en
      ? "Delivery is not complete until acceptance evidence is recorded."
      : "在完成驗收並留下證據前，不能視為已完成交付。";
  if (x.confirm)
    return en
      ? "A decision is still open and may create avoidable rework."
      : "決策尚未完成，可能造成後續返工或範圍不一致。";
  if (x.alerts?.includes("dependency"))
    return en
      ? "A prerequisite is still open and needs an owner."
      : "前置工作尚未完成，需要明確的負責人和下一步。";
  return en
    ? "Review the evidence before the next delivery checkpoint."
    : "請在下一個交付檢查點前核對相關證據。";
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
