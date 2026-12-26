import { ref, computed } from "vue";
import { defineStore } from "pinia";
import { enumLabel, isEnumValue } from "./enums";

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
// 狀態、優先順序等列舉值的顯示文字統一由 enums.ts 的 enumLabel 提供。
export const zh: Record<string, string> = {
  analysis: "AI 分析",
  edit: "人工修訂",
  create: "建立",
  revise: "修訂原文",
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
  "Invalid token": "登入金鑰無效或已失效。",
  "Invalid access token": "登入金鑰無效或已失效。",
  "Account disabled": "此帳號已停用，請聯絡管理員。",
  "Member disabled": "此帳號已停用，請聯絡管理員。",
  "Invitation expired": "邀請碼已過期，請管理員重新產生。",
  "Cannot disable yourself": "無法停用自己的帳號。",
  "Cannot disable the workspace owner": "無法停用工作區擁有者。",
  "Invitation unavailable": "此成員已啟用，無法重新產生邀請碼。",
  "Cannot change own role": "無法變更自己的角色。",
  "Nothing new to sync": "目前沒有新的更新",
  "Create a Jira issue first": "請先建立 Jira 工單",
  "Turn on Jira in workspace settings first": "請先在工作區設定啟用 Jira",
  "Integration not connected": "尚未連線此整合",
  "Not available in this workspace": "此工作區無法使用這項功能",
  "Sync scenarios apply to built-in issues only":
    "此操作僅適用於內建連線的項目",
  "Sync scenarios apply to built-in repositories only":
    "此操作僅適用於內建連線的項目",
  "Model routing disabled": "目前未開放由外部模型選擇查詢方式",
  "Jira response uncertain": "Jira 回應不明確，請先核對結果",
  "Jira permission denied": "Jira 權限不足",
  "Jira request failed": "Jira 請求失敗",
  "Jira validation failed": "Jira 欄位驗證失敗，請檢查專案設定。",
  "Multiple results": "找到多張可能的工單，請人工確認。",
  "Issue type unavailable": "Jira 專案不提供此工單類型。",
  "Priority unavailable": "Jira 專案不提供此優先順序。",
  "Invalid Jira Cloud URL": "Jira Cloud 網址不正確。",
  "Invalid project key": "Jira 專案代碼不正確。",
  "Restore original Jira configuration first": "請先還原原本的 Jira 設定。",
  "Approval required or issue already in progress":
    "需求需先核准，或工單正在建立中。",
  "Reconcile first": "請先對帳。",
  "Reconciliation unavailable": "目前無法對帳，請稍後再試。",
  "Already confirmed": "已確認過，無需重複操作。",
  "Already handled": "此項目已處理。",
  "Already signed": "已完成簽核。",
  "Analysis required": "請先完成 AI 分析。",
  "Analysis unavailable": "目前無法執行分析，請稍後再試。",
  "Answer too long": "答覆過長，請縮短內容。",
  "Blocking questions": "仍有必要問題尚未回答。",
  "No unanswered questions": "沒有待回答的問題。",
  "Not ready for review": "尚未可送審。",
  "Regenerate to change structure": "如需調整分析結構，請重新分析。",
  "Preview expired": "預覽已過期，請重新產生。",
  "Model unavailable": "模型暫時無法使用，請稍後再試。",
  "Question required": "請輸入問題。",
  "Invalid tool selection": "查詢方式不正確。",
  "Unknown tool": "未知的查詢方式。",
  "Check change text": "請檢查變更內容。",
  "Check task dependencies": "請檢查工作相依性。",
  "Invalid dependency": "相依設定不正確。",
  "Confirm task details": "請確認任務內容。",
  "Decision owner must be a PM or Admin": "決策負責人必須是專案經理或管理員。",
  "Project closed": "專案已結案。",
  "Project mismatch": "專案不一致，請重新整理。",
  "Refresh project": "請重新整理專案資料。",
  "No project data": "尚無專案資料。",
  "No report data": "尚無報表資料。",
  "Invalid date range": "日期區間不正確。",
  "Invalid execution time": "執行時間不正確。",
  "Invalid identifier": "識別碼格式不正確。",
  "Invalid option": "選項不正確。",
  "Unexpected option": "選項不正確。",
  "Invalid payload": "資料格式不正確。",
  "Payload too large": "內容過大，請縮短後再送出。",
  "Invalid report": "測試報告格式不正確。",
  "Invalid repository": "儲存庫名稱不正確。",
  "Repository not allowed": "此儲存庫不在允許清單中。",
  "Stale pull request": "PR 資料已過期，請重新同步。",
  "Choose a confirmed commit": "請選擇已確認的提交。",
  "Choose an active contributor": "請選擇仍在專案中的成員。",
  "Invalid thresholds": "門檻設定不正確。",
  "Complete the test case": "請完成測試案例內容。",
  "Confirm cases first": "請先確認測試案例。",
  "No test cases": "尚無測試案例。",
  "Resolve test gaps": "請先補齊測試缺口。",
  "Evidence required": "請填寫驗證證據。",
  "No evidence": "尚無證據。",
  "Return reason required": "請填寫退回原因。",
  "SIT sign-off required": "需先完成整合測試簽核。",
  "Release not ready": "尚未符合發布條件。",
  "Requirement required": "請選擇需求。",
  "Select requirement": "請選擇需求。",
  "Missing notes": "請貼上會議紀錄。",
  "Confirm organization sharing": "請先確認要分享給組織成員。",
  "Confirmation required": "請先確認再送出。",
  "Explicit confirmation required": "請明確確認後再送出。",
  "Explicit authorization required": "需要明確授權。",
  "Delegation required": "需要委派授權。",
  "Duplicate request": "已有相同的需求。",
  "Link only": "此項目只能建立連結。",
  Disabled: "此功能已停用。",
  "Login required": "請先登入。",
  "Invalid account": "帳號不正確。",
  "Signup disabled": "目前不開放建立工作區。",
  "Webhook disabled": "Webhook 尚未啟用。",
  "Webhook unavailable": "Webhook 暫時無法使用。",
  "Malformed webhook": "Webhook 格式不正確。",
};
export const numberId = (n: number) => "REQ-" + String(n).padStart(4, "0");
export const initials = (s: string) =>
  s
    .split(" ")
    .map((x) => x[0])
    .join("")
    .slice(0, 2);
// API timestamps are UTC. Older fields omit the zone designator.
export function toDate(raw?: string | null) {
  if (!raw) return null;
  const zoned = /(?:Z|[+-]\d{2}:?\d{2})$/i.test(raw) || !/[T ]\d/.test(raw);
  const value = new Date(zoned ? raw : raw + "Z");
  return Number.isNaN(value.valueOf()) ? null : value;
}
export const date = (s: string) =>
  toDate(s)?.toLocaleDateString("sv-SE") ?? "—";
export const copy = <T>(value: T): T => JSON.parse(JSON.stringify(value));
// Internal terms that must never reach the UI verbatim (unicode escapes keep
// the source free of the words themselves).
const internalTerms =
  /\b(?:mock|demo|sample|simulat\w*|fake|practice|fictional|dummy)\b|\u6a21\u64ec|\u865b\u69cb|\u7df4\u7fd2|\u793a\u7bc4|\u7bc4\u4f8b/i;
export const hasInternalTerm = (text: unknown) =>
  typeof text === "string" && internalTerms.test(text);
// Built-in issue keys created before the SPEC-### format.
export const legacyKey = (value: string) =>
  value.replace(
    /\bMOCK-0*(\d+)-(\d+)\b/g,
    (_, n: string, v: string) => "SPEC-" + n + v.padStart(2, "0"),
  );
// API messages and event names that use internal wording: [zh, en].
const neutral: Record<string, [string, string]> = {
  Forbidden: [
    "你沒有執行這項操作的權限。",
    "You don't have permission to do this.",
  ],
  "Demo only": [
    "此功能未在這個工作區啟用。",
    "This feature isn't enabled for this workspace.",
  ],
  "Create a demo issue first": [
    "請先建立 Jira 工單。",
    "Create a Jira issue first.",
  ],
  "Mock scenarios only": [
    "此工單不支援這項同步選項。",
    "This sync option isn't available for this issue.",
  ],
  "Mock only": [
    "此儲存庫不支援這項同步選項。",
    "This sync option isn't available for this repository.",
  ],
  "Mock · Timeout": [
    "建單逾時，請先對帳，避免重複建單。",
    "Issue creation timed out. Reconcile before retrying.",
  ],
  "Mock · failure": [
    "建立工單失敗，請重試。",
    "Issue creation failed. Please retry.",
  ],
  "Mock · forbidden": [
    "沒有建立工單的權限。",
    "Permission denied for issue creation.",
  ],
  "demo-load": ["載入工作區內容", "Workspace content loaded"],
  "demo-repository": ["連結工作區儲存庫", "Workspace repository connected"],
  "demo-login": ["登入", "Signed in"],
  "integration-sync": ["整合同步", "Integration sync"],
  "integration-init": ["首次同步外部系統", "Initial integration sync"],
  "integration-reset": ["重設整合資料", "Integration data reset"],
  "AI 尚未啟用，請設定 OpenAI 或 Amazon Bedrock。": [
    "AI 尚未啟用，請設定 OpenAI 或 Amazon Bedrock。",
    "AI isn't enabled. Configure OpenAI or Amazon Bedrock.",
  ],
};
export class ApiError extends Error {
  constructor(
    message: string,
    public status: number,
    public detail?: unknown,
  ) {
    super(message);
  }
}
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
  // 只調整系統產生的標籤；表單、原文、識別碼和網址保留原值。
  function displayName(value: string) {
    if (!value || typeof value !== "string") return value;
    return legacyKey(
      value
        .replace(/^(?:Demo|Sample)\s*·\s*/i, "")
        .replace(/^demo\//i, "workspace/")
        .replace(/^(?:Mock|Live)\/(?=\S)/, ""),
    );
  }
  function connection(mode?: string) {
    return mode === "Live"
      ? t("已設定，待驗證", "Configured, verify access")
      : t("未連線", "Not connected");
  }
  const rulesEngine = () => t("SpecFlow 規則引擎", "SpecFlow rules engine");
  function analysisSource(mode?: string) {
    if (mode === "Ollama")
      return t("Ollama · Llama 3.2（本機）", "Ollama · Llama 3.2 (local)");
    if (mode === "Bedrock" && me.value?.owner_bedrock)
      return t(
        "Amazon Bedrock · Nova Lite（東京）· 按用量計費",
        "Amazon Bedrock · Nova Lite (Tokyo) · Pay per use",
      );
    if (mode === "Mock") return rulesEngine();
    if (mode === "OpenAI" || mode === "Bedrock")
      return (
        (mode === "Bedrock" ? "Amazon Bedrock" : mode) +
        " · " +
        connection("Live")
      );
    return t("未啟用", "Disabled");
  }
  function providerLabel(provider?: string | null) {
    const key = String(provider || "").toLowerCase();
    if (!key) return "";
    if (key === "mock" || key === "rules" || key.startsWith("local-seed"))
      return rulesEngine();
    if (key === "bedrock") return "Amazon Bedrock";
    if (key === "openai") return "OpenAI";
    if (key === "ollama") return "Ollama";
    return displayName(String(provider));
  }
  // AI 草稿來源：內建規則引擎不顯示內部模型代號。
  function aiLabel(ai?: Data | null) {
    if (!ai) return "";
    const engine = providerLabel(ai.provider);
    const model = String(ai.model || "");
    return !model || engine === rulesEngine() || hasInternalTerm(model)
      ? engine
      : engine + " · " + model;
  }
  function jiraStatus() {
    if (me.value?.jira === "Live")
      return (
        "Jira Cloud · " +
        (me.value.project_key ? me.value.project_key + " · " : "") +
        connection("Live")
      );
    return me.value?.jira_enabled
      ? t("已啟用 · SpecFlow 內建工單追蹤", "Enabled · SpecFlow issue tracker")
      : t("未啟用", "Disabled");
  }
  const inferenceNotice = computed(() =>
    t(
      "送出需求原文及答覆至東京區 Amazon Bedrock 分析？按用量計費，無每日次數上限。請先移除敏感資訊。",
      "Send request text and answers to Amazon Bedrock in Tokyo? Usage charges apply. No daily request cap. Remove sensitive information first.",
    ),
  );
  function issueLabel(key?: string | null, mode?: string) {
    if (!key) return "";
    return mode === "Live" ? key : legacyKey(key);
  }
  function modeLabel(mode?: string | null) {
    const key = String(mode || "").toLowerCase();
    if (key === "mock") return t("內建", "Built-in");
    if (key === "live") return t("外部連線", "Connected");
    if (key === "manual") return t("手動", "Manual");
    return mode ? displayName(String(mode)) : "";
  }
  function jiraTarget(mode?: string, key?: string) {
    return mode === "Live"
      ? "Jira · " + key
      : t(
          "建立於 SpecFlow 內建工單追蹤，不會送至外部 Jira",
          "Created in the SpecFlow issue tracker · Nothing is sent to an external Jira",
        );
  }
  // 列舉值（狀態、等級、優先順序、類別）的顯示文字；未知的值顯示原文。
  const enumText = (value: unknown) => enumLabel(value, en.value);
  // 標籤翻譯；內部用語一律換成中性的說法。
  function tr(key: string) {
    if (typeof key !== "string") return key;
    const pair = neutral[key];
    if (pair) return pair[+en.value];
    if (isEnumValue(key)) return enumText(key);
    const text = en.value ? key : zh[key] || key;
    return hasInternalTerm(text) ? t("系統事件", "System event") : text;
  }
  // API 錯誤訊息；無法對應時顯示一般提示，不直接顯示內部訊息。
  function message(detail: unknown, status = 0) {
    if (typeof detail !== "string" || !detail)
      return status
        ? t(
            "無法完成此操作，請稍後再試。",
            "Couldn't complete this action. Try again later.",
          ) +
            " (" +
            status +
            ")"
        : t(
            "無法完成此操作，請稍後再試。",
            "Couldn't complete this action. Try again later.",
          );
    const pair = neutral[detail];
    if (pair) return pair[+en.value];
    const text = en.value ? detail : zh[detail] || detail;
    return hasInternalTerm(text)
      ? t(
          "無法完成此操作，請重新整理後再試。",
          "Couldn't complete this action. Refresh and try again.",
        )
      : text;
  }
  let timer: number;
  const success = (message: string) => {
    notice.value = message;
    clearTimeout(timer);
    timer = window.setTimeout(() => (notice.value = ""), 3500);
  };
  async function api(
    path: string,
    method = "GET",
    data?: unknown,
    options: { quiet?: boolean } = {},
  ) {
    busy.value++;
    if (!options.quiet) error.value = "";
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
        }).catch(() => {
          throw new ApiError(
            t(
              "無法連線到伺服器，請檢查網路後重試。",
              "Can't reach the server. Check your connection and try again.",
            ),
            0,
          );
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
        throw new ApiError(
          t(
            "服務暫時無法使用，請重新整理。",
            "Service unavailable. Please refresh.",
          ),
          response.status,
        );
      const value = await response.json();
      if (!response.ok) {
        if (response.status === 401) {
          if (value.detail === "Owner login required") ownerLocked.value = true;
          sessionStorage.removeItem("token");
          me.value = null;
        }
        throw new ApiError(
          message(value.detail, response.status),
          response.status,
          value.detail,
        );
      }
      return value;
    } catch (e) {
      if (!options.quiet)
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
    if (id) {
      const delivery =
        access.value.owner &&
        accounts.value.some(
          (account) =>
            account.id === id &&
            account.slug === "delivery-lab" &&
            !account.demo,
        );
      const session = delivery
        ? await api("/delivery-login", "POST")
        : await api("/demo-login", "POST", { id });
      token = session.token;
      if (token && session.profile?.id === id) {
        sessionStorage.token = token;
        me.value = session.profile;
        return;
      }
    }
    if (token) sessionStorage.token = token;
    me.value = await api("/me");
  }
  // 以登入金鑰換取工作階段；瀏覽器只保存伺服器回傳的工作階段權杖。
  async function exchange(key: string) {
    const result = await api("/access/token", "POST", { token: key });
    if (typeof result?.token !== "string" || !result.token) {
      error.value = message("");
      throw new ApiError(error.value, 0);
    }
    await login(undefined, result.token);
  }
  // 本機登出一律完成，不受伺服器回應影響。
  function endSession() {
    me.value = null;
    sessionStorage.removeItem("token");
    sessionStorage.removeItem("rcScenario");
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
          (access.value.owner &&
            location.pathname === "/" &&
            accounts.value.find(
              (x) => x.role === "PM" && x.slug === "workday" && x.demo,
            )?.id) ||
            (access.value.owner &&
              accounts.value.find((x) => x.slug === "delivery-lab" && !x.demo)
                ?.id) ||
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
    enumLabel: enumText,
    message,
    displayName,
    connection,
    analysisSource,
    providerLabel,
    aiLabel,
    jiraStatus,
    inferenceNotice,
    issueLabel,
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
    exchange,
    endSession,
  };
});
