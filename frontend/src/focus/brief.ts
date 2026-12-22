import type { Data } from "../store";
import { label } from "../rc/shared";
export const actions: Record<string, [string, string]> = {
  decision: ["確認決策", "Review decision"],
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
  if (x.action === "decision")
    return x.late
      ? en
        ? "Decision overdue"
        : "決策已逾期"
      : en
        ? "Decision needed"
        : "等待決定";
  if (x.blocked && x.action === "task")
    return en ? "Another item is blocked" : "同一需求另有工作受阻";
  if (x.blocked && x.action !== "late")
    return en ? "Work is blocked" : "開發受阻";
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
  if (x.late)
    return en ? "Project or milestone is overdue." : "專案或里程碑已逾期。";
  if (x.reason === "owner")
    return en
      ? "A delivery owner has not been assigned."
      : "交付工作尚未指派負責人。";
  if (x.waiting)
    return en ? "Acceptance or review is still open." : "驗收或審核仍未完成。";
  if (x.reason === "blocked")
    return en ? "A delivery task is blocked." : "專案中有工作受到阻礙。";
  if (x.change)
    return en
      ? "A recent scope change needs a decision."
      : "最近有範圍變更需要做決策。";
  return en
    ? "Review the project signals before the next checkpoint."
    : "請在下一個檢查點前核對專案狀態。";
}
export function projectRiskImpact(x: Data, en: boolean) {
  if (x.late)
    return en
      ? "The committed date or next milestone may be affected."
      : "已承諾的交期或下一個里程碑可能受到影響。";
  if (x.waiting)
    return en
      ? "The project cannot be considered ready until the open checks are closed."
      : "未完成確認前，不能把專案視為可以交付。";
  if (x.reason === "blocked")
    return en
      ? "Downstream work may wait for the blocker."
      : "後續工作可能必須等待阻礙排除。";
  return en
    ? "Open the project to confirm the owner and next action."
    : "請進入專案確認負責人和下一步。";
}
const titles: Record<string, string[]> = {
  scope: ["需求核准", "Scope approval"],
  development: ["開發工作", "Development"],
  ci: ["最新版本 CI", "Current CI"],
  tests: ["必要測試案例", "Required test cases"],
  sit: ["整合測試 SIT", "Integration testing"],
  uat: ["使用者驗收 UAT", "User acceptance"],
  defects: ["阻擋發布的缺陷", "Blocking defects"],
  change: ["需求變更重驗", "Change verification"],
  owner: ["發布負責人", "Release owner"],
  rollback: ["回復方案", "Rollback plan"],
  evidence: ["交付證據", "Delivery evidence"],
};
const reasons: Record<string, string[]> = {
  no_scope: ["請先關聯已核准的需求", "Link an approved requirement first"],
  approval: ["目前版本尚未核准，請人工審核", "Review the current version"],
  task_open: ["仍有工作未完成，請確認進度", "Check the outstanding task"],
  task_blocked: ["工作受阻，請協調支援", "Resolve the task blocker"],
  unlinked_jira: ["請確認建單並關聯 Jira", "Confirm and link a Jira issue"],
  jira_incomplete: [
    "Jira 尚未完成，請確認開發進度",
    "Check the open Jira issue",
  ],
  jira_stale: ["Jira 資料已過期，請同步", "Refresh the Jira snapshot"],
  sync_error: ["Jira 同步異常，請重新同步", "Retry Jira sync"],
  missing_code: ["請核對並關聯最新程式版本", "Confirm the current revision"],
  github_stale: ["GitHub 資料過期，請重新同步", "Refresh GitHub data"],
  github_sync_error: ["GitHub 同步失敗，請重試", "Retry GitHub sync"],
  ci_policy: [
    "請管理員設定必要的 CI 工作流程",
    "Ask an admin to specify required workflows",
  ],
  ci_failed: ["最新 CI 未通過，請查看失敗紀錄", "Review the failed CI run"],
  ci_unverified: [
    "最新 CI 尚未完成或缺少成功紀錄",
    "Current CI is pending or unverified",
  ],
  ci_expired: ["CI 結果過期，請重新執行", "Rerun expired CI checks"],
  failed: ["有測試未通過，請複測", "Retest failed cases"],
  report_failed: [
    "測試報告有失敗紀錄，請檢查",
    "Review the failing test report",
  ],
  missing_criteria: ["請確認驗收條件", "Review acceptance criteria"],
  missing_case: [
    "驗收條件缺少已確認的案例",
    "Confirm cases for uncovered criteria",
  ],
  stale: ["結果已過期或版本已變動，請複測", "Retest the current revision"],
  incomplete: ["請完成所有必要測試", "Run outstanding tests"],
  sit: ["請完成整合測試並簽核", "Complete SIT and sign off"],
  sit_rejected: ["整合測試已退回，請處理後重驗", "Resolve the rejected SIT"],
  uat: ["客戶尚未完成驗收，請安排簽核", "Arrange acceptance sign-off"],
  uat_rejected: ["驗收已退回，請確認原因", "Review the rejected UAT"],
  defect: ["請排除缺陷並完成複測", "Resolve and retest open defects"],
  revalidate: ["需求已變更，請重新驗證", "Revalidate the revised scope"],
  owner: ["請在計畫指派發布負責人", "Assign the project release owner"],
  rollback: ["請在計畫確認回復方案", "Confirm rollback in the plan"],
  gap: ["請檢查追溯紀錄", "Review traceability"],
};
export function releaseLabel(state: string, en: boolean) {
  return state === "ready"
    ? en
      ? "Ready to release"
      : "可以發布"
    : state === "blocked"
      ? en
        ? "Release blocked"
        : "目前不可發布"
      : en
        ? "Awaiting confirmation"
        : "等待確認";
}
export function readinessChecks(gate: Data | undefined, en: boolean) {
  return ((gate?.checks || []) as Data[]).map((x) => ({
    ...x,
    key: String(x.key),
    rid: x.rid as string | undefined,
    task_id: x.task_id as string | undefined,
    state: String(x.state),
    reason: x.reason,
    ready: x.state === "ready",
    label: (titles[x.key] || titles.evidence)[+en],
    detail: x.reason ? (reasons[x.reason] || reasons.gap)[+en] : "",
  }));
}
export function readinessLink(check: Data, project: string) {
  if (check.task_id) return "/tasks?task=" + check.task_id;
  if (check.reason === "no_scope") return { path: "/new", query: { project } };
  if (!check.rid)
    return { path: "/projects", query: { project, view: "readiness" } };
  if (check.key === "scope" || check.reason === "missing_criteria")
    return "/requirements/" + check.rid;
  if (check.key === "development")
    return "/requirements/" + check.rid + "?tab=delivery";
  const path = [
    "missing_code",
    "github_sync_error",
    "github_stale",
    "ci_policy",
  ].includes(check.reason)
    ? "github"
    : check.reason === "report_failed"
      ? "ci"
      : ["change", "evidence"].includes(check.key)
        ? "trace"
        : check.key;
  return "/" + path + "?rid=" + check.rid;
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
