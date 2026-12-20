import { ref, computed } from "vue";
import { defineStore } from "pinia";

export type Data = Record<string, any>;
export type Input = {
  title: string;
  customer: string;
  project: string;
  source: string;
  original: string;
  delivery: string | null;
};
export const blank = (): Input => ({
  title: "",
  customer: "",
  project: "",
  source: "Email",
  original: "",
  delivery: null,
});
export const valid = (v: Input) =>
  [v.customer, v.project, v.title, v.original].every((x) => x.trim());
export const statuses = [
  "Draft",
  "Analyzing",
  "Pending Clarification",
  "Pending Review",
  "Approved",
  "Rejected",
  "Jira Creating",
  "Jira Created",
  "Jira Failed",
  "Jira Unknown",
];
export const priorities = [
  "Must Have",
  "Should Have",
  "Could Have",
  "Won't Have This Release",
  "Unassigned",
];
export const zh: Record<string, string> = {
  ...Object.fromEntries(
    statuses.map((k, i) => [
      k,
      [
        "草稿",
        "分析中",
        "待釐清",
        "待審核",
        "已核准",
        "已退回",
        "建單中",
        "已建單",
        "建單失敗",
        "建單待確認",
      ][i],
    ]),
  ),
  Unassigned: "未指定",
  explicit: "原文陳述",
  inferred: "推論",
  proposed: "建議",
  unknown: "待確認",
  Email: "電子郵件",
  Meeting: "會議",
  "Customer Feedback": "客戶回饋",
  "Internal Request": "內部需求",
  "Support Ticket": "客服工單",
  analysis: "AI 分析",
  edit: "人工修訂",
  create: "建立",
  revise: "修訂原文",
  normal: "正常",
  exception: "異常",
  permission: "權限",
  boundary: "邊界",
  validation: "資料驗證",
  "Analysis unavailable. Refresh before retrying.":
    "目前無法送出分析，請重新整理後再試。",
  "Analysis failed. Original saved.": "分析失敗，原文已保存。",
  "Conflict. Please refresh.": "資料已異動，請重新整理。",
  "No match. Verify remotely.": "查無結果，請向遠端確認。",
  "Verified absent": "已確認遠端無此議題，可手動重試。",
  "Wait for Jira retry window": "請等候 Jira 限流時間結束再同步。",
  "Live reads disabled or unconfigured": "尚未啟用 Live 讀取，請檢查後端設定。",
  "Jira disabled": "組織已停用 Jira。",
  "Invalid sign-in": "電子郵件或密碼不正確。",
  "Invalid invitation": "邀請碼或信箱不正確，或已啟用。",
  "Account unavailable": "此電子郵件無法使用，請改用登入或詢問管理員。",
  "Describe the blocker": "請填寫受阻原因。",
  "No changes": "請先修改欄位或填寫留言。",
  "Retry later": "請稍候一分鐘再試。",
  "Not found": "找不到資料或無權檢視。",
  "Operation still running": "處理中，請等候五分鐘後再操作。",
  "No unresolved attempt or still in progress": "處理中，請稍後重新對帳。",
  "Session expired": "登入已逾時，請重新登入。",
};
export const numberId = (n: number) => "REQ-" + String(n).padStart(4, "0");
export const initials = (s: string) =>
  s
    .split(" ")
    .map((x) => x[0])
    .join("")
    .slice(0, 2);
export const date = (s: string) =>
  new Date(s + "Z").toLocaleDateString("sv-SE");
export const copy = <T>(value: T): T => JSON.parse(JSON.stringify(value));
export const useStore = defineStore("app", () => {
  const en = ref(localStorage.lang === "en"),
    busy = ref(0),
    error = ref(""),
    notice = ref(""),
    ready = ref(false);
  const me = ref<Data | null>(null),
    access = ref<Data>({}),
    accounts = ref<Data[]>([]);
  const canEdit = computed(() => ["Admin", "PM"].includes(me.value?.role));
  const t = (cn: string, eng: string) => (en.value ? eng : cn);
  const tr = (key: string) => (en.value ? key : zh[key] || key);
  let timer: number;
  const success = (message: string) => {
    notice.value = message;
    clearTimeout(timer);
    timer = window.setTimeout(() => (notice.value = ""), 3500);
  };
  async function api(path: string, method = "GET", data?: unknown) {
    busy.value++;
    error.value = "";
    try {
      const response = await fetch("/api" + path, {
        method,
        headers: {
          "Content-Type": "application/json",
          ...(sessionStorage.token
            ? { Authorization: "Bearer " + sessionStorage.token }
            : {}),
        },
        body: data ? JSON.stringify(data) : undefined,
      });
      const value = await response.json();
      if (!response.ok) {
        if (response.status === 401) {
          sessionStorage.removeItem("token");
          me.value = null;
        }
        throw new Error(tr(value.detail) || String(response.status));
      }
      return value;
    } catch (e) {
      error.value = e instanceof Error ? e.message : String(e);
      throw e;
    } finally {
      busy.value--;
    }
  }
  async function login(id?: string, token?: string) {
    if (id) token = (await api("/demo-login", "POST", { id })).token;
    if (token) sessionStorage.token = token;
    me.value = await api("/me");
  }
  async function init() {
    try {
      access.value = await api("/access");
      accounts.value = await api("/accounts");
      if (sessionStorage.token) await login();
      else if (
        access.value.auto_demo &&
        accounts.value.length &&
        !sessionStorage.signedOut &&
        location.pathname !== "/login"
      )
        await login(
          accounts.value.find((x) => x.role === "PM" && x.slug === "a")?.id ||
            accounts.value[0].id,
        );
    } catch {
      /* 訊息由共用錯誤列顯示 */
    } finally {
      ready.value = true;
    }
  }
  return {
    en,
    t,
    tr,
    api,
    busy,
    error,
    notice,
    success,
    me,
    accounts,
    access,
    canEdit,
    ready,
    init,
    login,
  };
});
