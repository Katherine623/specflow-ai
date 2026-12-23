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
  source: "Internal Request",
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
  "Must Have": "必要",
  "Should Have": "重要",
  "Could Have": "選配",
  "Won't Have This Release": "本次不納入",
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
  "Confirm Bedrock analysis": "分析設定已更新，請重新整理後再確認送出。",
  "Bedrock input too long": "需求及答覆過長，請縮短內容後再試。",

  "Conflict. Please refresh.": "資料已異動，請重新整理。",
  "No match. Verify remotely.": "查無結果，請向遠端確認。",
  "Verified absent": "已確認遠端無此議題，可手動重試。",
  "Wait for Jira retry window": "請等候 Jira 限流時間結束再同步。",
  "Live reads disabled or unconfigured": "尚未啟用 Live 讀取，請檢查後端設定。",
  "Jira disabled": "組織已停用 Jira。",
  "Circular dependency": "工作不可互相依賴，請調整前置工作。",
  "Update the linked task": "這項待辦已連到團隊任務，請從看板更新。",
  "Action already completed": "已完成的待辦可以連到既有任務。",
  "Already linked": "這項待辦已有團隊任務，請重新整理。",
  "No priority items": "目前沒有需要優先處理的工作。",
  "Unfinished prerequisites": "請先完成前置工作。",
  "Project already exists": "已有同名專案。",
  "Reopen dependent work first": "請先重開後續工作。",
  "Check dates": "請核對日期區間。",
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
  const ownerLocked = ref(false);
  const me = ref<Data | null>(null),
    access = ref<Data>({}),
    accounts = ref<Data[]>([]);
  const canEdit = computed(() => ["Admin", "PM"].includes(me.value?.role));
  const t = (cn: string, eng: string) => (en.value ? eng : cn);
  // 僅調整系統產生的標籤，表單、原文、識別碼和網址保留原值。
  function displayName(value: string) {
    if (!me.value?.demo || !value) return value;
    return value.replace(/^Demo\s*·\s*/i, "").replace(/^demo\//, "workspace/");
  }
  function connection(mode?: string) {
    return mode === "Live"
      ? t("已設定，待驗證", "Configured, verify access")
      : t("未連線", "Not connected");
  }
  function analysisSource(mode?: string) {
    if (mode === "Ollama")
      return t("Ollama · Llama 3.2（本機）", "Ollama · Llama 3.2 (local)");
    if (mode === "Bedrock" && me.value?.owner_bedrock)
      return t(
        "Amazon Bedrock · Nova Lite（東京）· 按用量計費",
        "Amazon Bedrock · Nova Lite (Tokyo) · Pay per use",
      );
    if (mode === "Mock")
      return t(
        "本機規則草稿，未連線至 AI 模型",
        "Local rule-based drafts · No AI model connected",
      );
    if (mode === "OpenAI" || mode === "Bedrock")
      return (
        (mode === "Bedrock" ? "Amazon Bedrock" : mode) +
        " · " +
        connection("Live")
      );
    return t("未啟用", "Disabled");
  }
  const inferenceNotice = computed(() =>
    t(
      "送出需求原文及答覆至東京區 Amazon Bedrock 分析？按用量計費，無每日次數上限。請先移除敏感資訊。",
      "Send request text and answers to Amazon Bedrock in Tokyo? Usage charges apply. No daily request cap. Remove sensitive information first.",
    ),
  );
  function issueLabel(key?: string | null, mode?: string) {
    if (!key || mode === "Live") return key || "";
    return key.replace(
      /^MOCK-(\d+)-(\d+)$/,
      t("工作區工單 #$1-$2", "Local issue #$1-$2"),
    );
  }
  function issueSearch(query: string) {
    const match = query
      .trim()
      .match(/^(?:工作區工單|Local issue)\s*#(\d+-\d+)$/i);
    return match ? "MOCK-" + match[1] : query;
  }
  function modeLabel(mode?: string) {
    if (mode === "Mock") return t("工作區模擬", "Simulated");
    return mode === "Live" ? t("外部服務", "External service") : mode;
  }
  function jiraTarget(mode?: string, key?: string) {
    return mode === "Live"
      ? "Jira · " + key
      : t(
          "僅在此工作區建立模擬工單，不會送至 Jira",
          "Simulated issue only · Nothing will be sent to Jira",
        );
  }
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
      const send = () =>
        fetch("/api" + path, {
          method,
          headers: {
            "Content-Type": "application/json",
            ...(sessionStorage.token
              ? { Authorization: "Bearer " + sessionStorage.token }
              : {}),
          },
          body: data ? JSON.stringify(data) : undefined,
        });
      let response = await send();
      if (method === "GET" && [502, 503, 504].includes(response.status)) {
        await new Promise((resolve) => window.setTimeout(resolve, 900));
        response = await send();
      }
      if (
        !response.headers.get("content-type")?.includes("application/json") &&
        !response.ok
      )
        throw new Error(
          t(
            "服務暫時無法使用，請重新整理。",
            "Service unavailable. Please refresh.",
          ),
        );
      const value = await response.json();
      if (!response.ok) {
        if (response.status === 401) {
          if (value.detail === "Owner login required") ownerLocked.value = true;
          sessionStorage.removeItem("token");
          me.value = null;
        }
        throw new Error(tr(value.detail) || String(response.status));
      }
      return value;
    } catch (e) {
      error.value = ownerLocked.value
        ? ""
        : e instanceof Error
          ? e.message
          : String(e);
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
      if (access.value.owner_locked) {
        ownerLocked.value = true;
        sessionStorage.removeItem("token");
        return;
      }
      if (access.value.owner && location.pathname === "/presentation") return;
      accounts.value = await api("/accounts");
      if (sessionStorage.token) await login();
      else if (
        access.value.auto_demo &&
        accounts.value.length &&
        !sessionStorage.signedOut &&
        location.pathname !== "/login"
      )
        await login(
          accounts.value.find((x) => x.role === "PM" && x.slug === "workday")
            ?.id ||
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
    displayName,
    connection,
    analysisSource,
    inferenceNotice,
    issueLabel,
    issueSearch,
    modeLabel,
    jiraTarget,
    api,
    busy,
    error,
    notice,
    success,
    me,
    accounts,
    ownerLocked,
    access,
    canEdit,
    ready,
    init,
    login,
  };
});
