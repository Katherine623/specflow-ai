import {
  LayoutDashboard,
  ListTodo,
  FileChartColumn,
  Files,
  Sparkles,
  GitCompareArrows,
  Layers,
  GitPullRequest,
  Workflow,
  Table2,
  ListChecks,
  FlaskConical,
  ClipboardCheck,
  Bug,
  MessagesSquare,
  ShieldAlert,
  BookOpen,
  Mic,
  Plug,
  Users,
  ScrollText,
  ChartNoAxesCombined,
  Settings2,
  Building2,
  PlayCircle,
} from "lucide-vue-next";
export const groups = [
  ["總覽", "Overview"],
  ["需求", "Requirements"],
  ["交付", "Delivery"],
  ["品質", "Quality"],
  ["智慧分析", "Intelligence"],
  ["管理", "Administration"],
];
export const menu = [
  ["/", "儀表板", "Dashboard", LayoutDashboard, 0],
  ["/tasks", "任務與進度", "Team tasks", ListTodo, 0],
  ["/reports", "管理報表", "Executive reports", FileChartColumn, 0],
  ["/demo", "示範中心", "Demo center", PlayCircle, 0],
  ["/requirements", "需求清單", "Requirements", Files, 1],
  ["/new", "AI 分析", "AI analysis", Sparkles, 1],
  ["/impact", "變更影響", "Change impact", GitCompareArrows, 1],
  ["/crm", "客戶案件", "Salesforce CRM", Building2, 1],
  ["/jira", "Jira 交付", "Jira delivery", Layers, 2],
  ["/github", "GitHub 動態", "GitHub activity", GitPullRequest, 2],
  ["/ci", "持續整合", "CI/CD", Workflow, 2],
  ["/trace", "追溯矩陣", "Traceability", Table2, 2],
  ["/tests", "測試管理", "Test management", ListChecks, 3],
  ["/sit", "整合測試", "SIT", FlaskConical, 3],
  ["/uat", "使用者驗收", "UAT", ClipboardCheck, 3],
  ["/defects", "缺陷管理", "Defects", Bug, 3],
  ["/copilot", "專案助手", "AI Copilot", MessagesSquare, 4],
  ["/risks", "風險中心", "Risk center", ShieldAlert, 4],
  ["/knowledge", "知識庫", "Knowledge base", BookOpen, 4],
  ["/meetings", "會議整理", "Meeting intelligence", Mic, 4],
  ["/integrations", "整合服務", "Integrations", Plug, 5],
  ["/users", "成員與角色", "Users and roles", Users, 5],
  ["/audit", "稽核紀錄", "Audit logs", ScrollText, 5],
  ["/evaluation", "AI 評估", "AI evaluation", ChartNoAxesCombined, 5],
  ["/settings", "設定", "Settings", Settings2, 5],
] as const;
export function allowed(path: string, role: string, demo: boolean) {
  if (["/users", "/audit"].includes(path)) return role === "Admin";
  if (path === "/new") return ["Admin", "PM"].includes(role);
  if (path === "/demo" || path === "/evaluation") return demo;
  return true;
}
export const routes = menu
  .filter((x) => !["/", "/requirements", "/new", "/settings"].includes(x[0]))
  .map(([path]) => ({
    path,
    component:
      path === "/users"
        ? () => import("../Settings.vue")
        : path === "/jira"
          ? () => import("../Dashboard.vue")
          : () => import("./Workspace.vue"),
  }));
