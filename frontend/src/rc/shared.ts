import { inject, type InjectionKey, type Ref, type ComputedRef } from "vue";
import type { Data } from "../store";
import { useStore } from "../store";
export type Ctx = {
  items: Ref<Data[]>;
  r: ComputedRef<Data | undefined>;
  rid: Ref<string>;
  page: string;
  data: Ref<Data>;
  target: ComputedRef<Data>;
  refresh: () => Promise<void>;
  run: (path: string, body?: Data, method?: string) => Promise<any>;
  url: ComputedRef<string>;
  appliedUrl: Ref<string>;
  query: Ref<Data>;
  fetchData: () => Promise<void>;
};
export const key: InjectionKey<Ctx> = Symbol();
export const useRc = () => inject(key)!;
export const pct = (n?: number | null) => (n == null ? "N/A" : n + "%");
export function asText(v: any): string {
  if (v == null || v === "") return "—";
  if (Array.isArray(v)) return v.map(asText).join(" · ") || "—";
  if (typeof v === "object")
    return (
      Object.entries(v)
        .map(([k, x]) => k + " " + asText(x))
        .join(" · ") || "—"
    );
  return String(v);
}
export async function download(path: string, name: string) {
  const s = useStore();
  try {
    const res = await fetch("/api" + path, {
      headers: { Authorization: "Bearer " + sessionStorage.token },
    });
    if (!res.ok) throw Error();
    const a = document.createElement("a");
    a.href = URL.createObjectURL(await res.blob());
    a.download = name;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 5000);
  } catch {
    s.error = s.t("匯出失敗", "Export failed");
  }
}
export const asc = (a: any, b: any) =>
  asText(a).localeCompare(asText(b), undefined, { numeric: true });
export const zh: Record<string, string> = {
  requirements: "需求涵蓋",
  acceptance: "驗收條件覆蓋",
  execution: "執行覆蓋",
  pass: "通過率",
  uat: "驗收完成",
  complete: "完整追溯",
  health: "健康度",
  delivery: "交付率",
  overdue: "逾期",
  cycleHours: "開發週期 h",
  leadHours: "交付前置 h",
  reviewHours: "首次審查 h",
  build: "建置成功",
  coverage: "測試覆蓋",
  defects: "未結缺陷",
  scopeChanges: "範圍變更",
  high: "高風險",
  aiUsage: "AI 使用次數",
  aiCost: "AI 成本 USD",
  aiAdoption: "草稿採用率",
  unlinked_jira: "未建單",
  jira_incomplete: "Jira 尚未完成",
  sync_error: "Jira 同步待核對",
  missing_code: "缺開發證據",
  missing_case: "缺案例",
  missing_criteria: "缺驗收條件",
  stale: "證據過期",
  incomplete: "待執行",
  failed: "失敗",
  sit: "缺 SIT",
  revalidate: "需重新驗證",
  closed_without_evidence: "已完成但缺證據",
  report_failed: "報告失敗",
  blocked: "受阻",
  missing_owner: "未指派",
  ci_failed: "CI 失敗",
  ci_policy: "尚未設定必要的 CI 流程",
  ci_expired: "CI 結果已過期",
  github_stale: "GitHub 資料已過期",
  jira_stale: "Jira 資料已過期",
  ci_unverified: "CI 尚待確認",
  github_sync_error: "GitHub 同步異常",
  missing_tests: "缺少測試",
  scope_change: "範圍變更",
  pending_approval: "待核准",
  delayed_uat: "待業務驗收",
  defect: "缺陷未解",
  stale_pr: "PR 停滯",
  dependency_delay: "相依延遲",
  tests_failed: "測試異常",
  unverified_code: "未核對開發成果",
  Business: "業務",
  Frontend: "前端",
  Backend: "後端",
  Database: "資料庫",
  API: "API",
  Security: "安全",
  Integration: "整合",
  Testing: "測試",
  Schedule: "時程",
  Dependency: "相依",
  Confirmed: "已確認",
  Inferred: "推論",
  Proposed: "建議",
  Unknown: "待確認",
  Pending: "待確認",
  Suggested: "候選",
  Explicit: "手動指定",
  Rejected: "已退回",
  Passed: "通過",
  Failed: "失敗",
  Stale: "已過期",
  Open: "未結",
  Closed: "已結案",
  High: "高",
  Medium: "中",
  todo: "待開始",
  doing: "進行中",
  done: "已完成",
  owner: "待指派",
  merged: "已合併",
  closed: "已關閉",
  open: "開啟中",
  Low: "低",
  validate_scope: "核實需求範圍",
  review_ui: "檢視介面",
  review_logic: "核對服務邏輯",
  review_schema: "檢查結構變更",
  review_contract: "核對契約",
  review_permissions: "複查權限",
  verify_integration: "驗證串接",
  retest: "回歸測試",
  confirm_date: "確認日期",
  check_dependency: "核對相依",
  request: "需求原文",
  access_review: "涉及權限",
  changed_file: "修改檔案",
  document_match: "文件比對",
  linked_jira: "已連結工單",
  similar_request: "相似需求",
  linked_case: "關聯案例",
  requested_date: "期望日期",
};
export const label = (v: string, en: boolean) =>
  en ? v.replaceAll("_", " ") : zh[v] || v;
