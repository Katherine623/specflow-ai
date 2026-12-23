import { flushPromises, mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { afterEach, beforeAll, beforeEach, expect, it, vi } from "vitest";
import { createMemoryHistory, createRouter } from "vue-router";
import { enumLabel, isEnumValue } from "./enums";
import { useStore } from "./store";
import Grid from "./rc/Grid.vue";
import ProgressPill from "./ProgressPill.vue";
import Review from "./Review.vue";

// 後端與外部系統（Jira、GitHub、CI、Salesforce）會回傳且畫面會顯示的列舉值。
const backendValues = [
  ...["Low", "Medium", "High", "Critical", "Highest", "Lowest"],
  ...["Draft", "Analyzing", "Pending Clarification", "Pending Review"],
  ...["Approved", "Rejected", "Jira Creating", "Jira Created", "Jira Failed"],
  ...["Jira Unknown", "Must Have", "Should Have", "Could Have", "Unassigned"],
  ...["Won't Have This Release", "Blocking", "Important", "Optional"],
  ...["Not Started", "In Progress", "Passed", "Failed", "Blocked", "Skipped"],
  ...["Retest Required", "Pending", "Stale", "Open", "Monitoring", "Closed"],
  ...["Risk", "Assumption", "Issue", "Dependency", "To Do", "Done"],
  ...["Testing", "In Testing", "In QA", "Ready for QA", "Ready for Test"],
  ...["Reopened", "On Hold", "In Review", "Story", "Task", "Bug", "Epic"],
  ...["todo", "doing", "blocked", "done", "pending", "passed", "failed"],
  ...["retest", "open", "closed", "merged", "approved", "success", "failure"],
  ...["cancelled", "skipped", "planned", "active", "paused", "urgent", "high"],
  ...["explicit", "inferred", "proposed", "unknown", "Confirmed", "Suggested"],
  ...["Email", "Meeting", "Customer Feedback", "Internal Request"],
  ...["Support Ticket", "normal", "exception", "permission", "boundary"],
  ...["validation", "integration", "Specification", "Architecture"],
  ...["History", "Notes", "Code", "Diff", "Confluence draft", "New"],
  ...["Working", "Escalated", "meeting-draft", "test-draft", "sign-UAT"],
];
// 畫面上不應出現的原始英文列舉值。
const raw =
  /\b(Critical|High|Medium|Low|Approved|Rejected|Pending|Passed|Failed|Open|Closed|Draft|In Progress|Done|Blocked|To Do|Must Have|Should Have|Could Have|Unassigned|Risk|Monitoring|Story|success|failure|merged|true|false)\b/;

beforeAll(() => {
  HTMLDialogElement.prototype.showModal ??= function (this: HTMLDialogElement) {
    this.setAttribute("open", "");
  };
});
beforeEach(() => {
  setActivePinia(createPinia());
  useStore().en = false;
});
afterEach(() => vi.unstubAllGlobals());

it("依需求對應風險、狀態與優先順序的中文名稱，未知值原樣顯示", () => {
  const expected: Record<string, string> = {
    High: "高",
    Medium: "中",
    Low: "低",
    Critical: "極高",
    Approved: "已核准",
    Rejected: "已退回",
    Pending: "待處理",
    Passed: "通過",
    Failed: "未通過",
    Open: "未結",
    Closed: "已結案",
    Draft: "草稿",
    "In Progress": "進行中",
    Done: "已完成",
    Blocked: "受阻",
    "To Do": "待處理",
    "Must Have": "必要",
    "Should Have": "應有",
    "Could Have": "可有",
    Unassigned: "未指定",
  };
  for (const [value, zh] of Object.entries(expected)) {
    expect(enumLabel(value, false)).toBe(zh);
    expect(enumLabel(value, true)).toBe(value);
  }
  expect(enumLabel("IN_PROGRESS", false)).toBe("進行中");
  expect(enumLabel("in progress", true)).toBe("In Progress");
  expect(enumLabel("success", true)).toBe("Success");
  expect(enumLabel("Custom Jira Stage", false)).toBe("Custom Jira Stage");
  expect(enumLabel("High priority customer", false)).toBe(
    "High priority customer",
  );
  // 稽核代碼只比對完全相同的值，一般標題不會被誤譯。
  expect(enumLabel("settings", false)).toBe("更新設定");
  expect(enumLabel("Settings", false)).toBe("Settings");
  expect(enumLabel(null, false)).toBe("");
});

it("逐一檢查後端列舉值：中文只保留縮寫，英文不出現底線代碼", () => {
  for (const value of backendValues) {
    expect(isEnumValue(value), value).toBe(true);
    const zh = enumLabel(value, false);
    expect(
      zh.replace(/\b(?:SIT|UAT|Jira|Confluence|Bedrock|RAID)\b/g, ""),
      value,
    ).not.toMatch(/[A-Za-z]{2,}/);
    const en = enumLabel(value, true);
    expect(en, value).not.toMatch(/_/);
    expect(en[0], value).toBe(en[0].toUpperCase());
  }
});

it("表格逐格掃描：狀態、等級、類別、布林值與代碼清單以中文顯示，標題維持原文", () => {
  const page = mount(Grid, {
    props: {
      rows: [
        {
          title: "Open banking export",
          status: "Pending Review",
          severity: "High",
          category: "Risk",
          raid: "Monitoring",
          sit: "Pending",
          uat: "Passed",
          jira_status: "In Progress",
          conclusion: "failure",
          state: "merged",
          merged: true,
          priority: "Must Have",
          checks: ["Done", "Blocked"],
        },
      ],
      cols: {
        title: "Title",
        status: "Status",
        severity: "Severity",
        category: "Category",
        raid: "RAID",
        sit: "SIT",
        uat: "UAT",
        jira_status: "Jira",
        conclusion: "CI",
        state: "PR",
        merged: "Merged",
        priority: "Priority",
        checks: "Checks",
      },
    },
  });
  const [title, ...cells] = page.findAll("tbody td span");
  expect(title.text()).toBe("Open banking export");
  for (const cell of cells) {
    expect(cell.text()).not.toMatch(raw);
    expect(cell.attributes("title")).not.toMatch(raw);
  }
  expect(cells.map((x) => x.text())).toEqual([
    "待審核",
    "高",
    "風險",
    "監控中",
    "待處理",
    "通過",
    "進行中",
    "失敗",
    "已合併",
    "是",
    "必要",
    "已完成 · 受阻",
  ]);
});

it("Jira 狀態標籤與需求頁的風險、優先順序及工單預覽不顯示原始英文值", async () => {
  expect(
    mount(ProgressPill, {
      props: { kind: "stage", value: "testing", text: "Ready for QA" },
    }).text(),
  ).toBe("待測試");
  const item = (id: string, extra: object = {}) => ({
    id,
    content: "內容 " + id,
    classification: "explicit",
    source_reference: "原文",
    review_status: "pending",
    ...extra,
  });
  const doc = {
    id: "r1",
    number: 7,
    version: 1,
    revision: 1,
    status: "Pending Review",
    owner: "Ann Lee",
    input: {
      title: "報表下載",
      customer: "澄光零售",
      project: "營運報表",
      source: "Email",
      original: "主管需要下載部門報表。",
      delivery: null,
    },
    result: {
      summary: item("SUM"),
      questions: [],
      risks: [
        item("RISK-1", {
          level: "High",
          probability: "Medium",
          impact: "Critical",
          mitigation: "上線前測試",
          owner: "PM",
        }),
      ],
      criteria: [item("AC-1", { content: "Given 主管 When 下載 Then 成功" })],
      objective: item("OBJ"),
      story: item("US"),
      functional: [item("FR-1")],
      nonfunctional: [],
      missing: [],
      impact: [],
      priority: item("PRI", { value: "Should Have" }),
      jira: item("JIRA", {
        summary: "報表下載",
        issue_type: "Story",
        labels: ["spec"],
      }),
    },
    ai: null,
    issue: null,
    error: null,
    history: [],
    feedback: [],
    events: [],
  };
  vi.stubGlobal(
    "fetch",
    vi.fn(
      async (url: string) =>
        new Response(JSON.stringify(url === "/api/examples" ? [] : doc), {
          headers: { "content-type": "application/json" },
        }),
    ),
  );
  useStore().me = { id: "m1", name: "Ann Lee", role: "Viewer" };
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: "/requirements/:id", component: Review },
      { path: "/:p(.*)*", component: { template: "<div />" } },
    ],
  });
  await router.push("/requirements/r1");
  const page = mount(
    { template: "<RouterView />" },
    {
      global: {
        plugins: [router],
        stubs: {
          ChangeReview: true,
          Checklist: true,
          DeliveryPanel: true,
          ActivityTimeline: true,
        },
      },
    },
  );
  await flushPromises();
  const risk = page.findAll("#risks .risk").map((x) => x.text());
  expect(risk.slice(0, 3)).toEqual(["等級高", "機率中", "影響極高"]);
  expect(page.get("#priority").text()).toContain("應有");
  expect(page.get("#jira").text()).toContain("故事");
  for (const block of page.findAll(".blockitem"))
    expect(block.text()).not.toMatch(raw);
  expect(page.get(".review .badge").text()).toBe("待審核");
  page.unmount();
});
