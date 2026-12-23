import { flushPromises, mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { afterEach, beforeAll, beforeEach, expect, it, vi } from "vitest";
import { createMemoryHistory, createRouter } from "vue-router";
import { useStore } from "../store";
import HubDigest from "./HubDigest.vue";
import Integrations from "./Integrations.vue";

type Call = { url: string; method: string; body?: unknown };
type Reply = [number, unknown];

const hub = () => ({
  systems: [
    {
      key: "github",
      name: "GitHub",
      status: "active",
      last_sync: "2026-12-22T08:00:00Z",
      summary: "3 個 PR 待審查",
      summary_en: "3 pull requests awaiting review",
    },
    {
      key: "salesforce",
      name: "Salesforce",
      status: "active",
      last_sync: "2026-12-22T09:00:00",
      summary: "2 筆新客戶案件",
      summary_en: "2 new customer cases",
    },
    {
      key: "jira",
      name: "Jira",
      status: "active",
      last_sync: null,
      summary: "5 張工單進行中",
      summary_en: "5 issues in progress",
    },
    {
      key: "confluence",
      name: "Confluence",
      status: "not_configured",
      last_sync: null,
      summary: "尚未連線",
      summary_en: "Not connected",
    },
  ],
  events: [
    {
      id: "e1",
      system: "salesforce",
      title: "新客戶案件：報表匯出",
      title_en: "New case: report export",
      detail: "客戶要求本月上線",
      detail_en: "Customer asks for this month",
      at: "2026-12-22T09:00:00Z",
      action: {
        kind: "post",
        path: "/api/crm/c1/draft?confirm=true",
        label: "建立需求",
        label_en: "Create request",
      },
    },
    {
      id: "e2",
      system: "jira",
      title: "SPEC-202 已完成",
      title_en: "SPEC-202 is done",
      detail: "",
      detail_en: "",
      at: "2026-12-22T08:30:00Z",
      action: {
        kind: "link",
        href: "/requirements/r2?tab=delivery",
        label: "查看交付",
        label_en: "View delivery",
      },
    },
    {
      id: "e3",
      system: "github",
      title: "PR #12 已合併",
      title_en: "PR #12 merged",
      detail: "",
      detail_en: "",
      at: "2026-12-22T08:00:00Z",
      action: {
        kind: "link",
        href: "javascript:alert(1)",
        label: "開啟",
        label_en: "Open",
      },
    },
    {
      id: "e4",
      system: "confluence",
      title: "規格頁已更新",
      title_en: "Spec page updated",
      detail: "",
      detail_en: "",
      at: "2026-12-21T08:00:00Z",
      action: null,
    },
  ],
});

let calls: Call[] = [];
function serve(routes: Record<string, (call: Call) => Reply>) {
  calls = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, init: RequestInit = {}) => {
      const call: Call = {
        url,
        method: init.method || "GET",
        body: init.body ? JSON.parse(String(init.body)) : undefined,
      };
      calls.push(call);
      const [status, body] = routes[call.method + " " + url]?.(call) || [
        404,
        { detail: "Not found" },
      ];
      return new Response(JSON.stringify(body), {
        status,
        headers: { "content-type": "application/json" },
      });
    }),
  );
}
function app(component: object, path = "/integrations") {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: "/integrations", component: { template: "<div />" } },
      { path: "/requirements/:id", component: { template: "<div />" } },
      { path: "/:pathMatch(.*)*", component: { template: "<div />" } },
    ],
  });
  router.push(path);
  return { router, page: mount(component, { global: { plugins: [router] } }) };
}
beforeAll(() => {
  // jsdom 尚未實作 <dialog> 的 showModal。
  HTMLDialogElement.prototype.showModal ??= function (this: HTMLDialogElement) {
    this.setAttribute("open", "");
  };
});
beforeEach(() => setActivePinia(createPinia()));
afterEach(() => vi.unstubAllGlobals());

it("整合中心依固定順序顯示狀態、最後同步與動態，只連到站內或 http(s) 網址", async () => {
  serve({ "GET /api/hub": () => [200, hub()] });
  const s = useStore();
  s.en = false;
  s.me = { role: "PM" };
  const { page } = app(Integrations);
  await flushPromises();
  expect(page.findAll(".hubCard h2").map((x) => x.text())).toEqual([
    "Salesforce",
    "Confluence",
    "Jira",
    "GitHub",
  ]);
  const cards = page.findAll(".hubCard");
  expect(cards[0].text()).toContain("已連線");
  expect(cards[0].text()).toContain("2 筆新客戶案件");
  expect(cards[1].text()).toContain("尚未設定");
  expect(cards[1].get(".hubSync").attributes("disabled")).toBeDefined();
  expect(cards[2].text()).toContain("尚未同步");
  expect(page.findAll(".hubEvents li")).toHaveLength(4);
  expect(page.get(".hubEvents a").attributes("href")).toBe(
    "/requirements/r2?tab=delivery",
  );
  expect(page.find('a[href^="javascript"]').exists()).toBe(false);
  await page.findAll(".hubFilters button")[3].trigger("click");
  expect(page.findAll(".hubEvents li")).toHaveLength(1);
  expect(page.get(".hubEvents").text()).toContain("SPEC-202");
  s.en = true;
  await flushPromises();
  expect(page.text()).toContain("2 new customer cases");
  expect(page.text()).toContain("SPEC-202 is done");
});

it("只有專案經理與管理員能同步；沒有新資料時在卡片上說明，動作可建立需求", async () => {
  const fresh = {
    id: "e9",
    system: "salesforce",
    title: "已同步 2 筆案件",
    title_en: "2 cases synced",
    detail: "",
    detail_en: "",
    at: "2026-12-23T01:00:00Z",
    action: null,
  };
  serve({
    "GET /api/hub": () => [200, hub()],
    "POST /api/hub/salesforce/sync": () => [200, { event: fresh }],
    "POST /api/hub/jira/sync": () => [409, { detail: "Nothing new to sync" }],
    "POST /api/crm/c1/draft?confirm=true": () => [200, { id: "r9" }],
  });
  const s = useStore();
  s.en = false;
  s.me = { role: "Viewer" };
  const viewer = app(Integrations).page;
  await flushPromises();
  expect(viewer.findAll(".hubSync")).toHaveLength(0);
  expect(viewer.findAll("button.hubAction")).toHaveLength(0);
  viewer.unmount();

  s.me = { role: "PM" };
  const { page, router } = app(Integrations);
  await flushPromises();
  const sync = () => page.findAll(".hubSync");
  await sync()[0].trigger("click");
  await flushPromises();
  expect(
    calls.some(
      (x) => x.method === "POST" && x.url === "/api/hub/salesforce/sync",
    ),
  ).toBe(true);
  expect(page.get(".hubEvents").text()).toContain("已同步 2 筆案件");
  expect(s.notice).toContain("Salesforce");
  await sync()[2].trigger("click");
  await flushPromises();
  expect(page.findAll(".hubCard")[2].get(".hubNote").text()).toBe(
    "目前沒有新的更新",
  );
  expect(s.error).toBe("");
  await page.get("button.hubAction").trigger("click");
  await flushPromises();
  expect(calls.at(-1)).toMatchObject({
    method: "POST",
    url: "/api/crm/c1/draft?confirm=true",
  });
  expect(router.currentRoute.value.fullPath).toBe("/requirements/r9");
});

it("首頁外部動態只列最新三筆，整合中心無法使用時不顯示也不跳錯誤", async () => {
  serve({ "GET /api/hub": () => [200, hub()] });
  const s = useStore();
  s.en = false;
  const { page } = app(HubDigest, "/");
  await flushPromises();
  expect(page.get("h2").text()).toBe("外部動態");
  const links = page.findAll("a").map((x) => x.attributes("href"));
  expect(links[0]).toBe("/integrations");
  expect(page.findAll(".hubDigestItem")).toHaveLength(3);
  expect(links).toContain("/requirements/r2?tab=delivery");
  page.unmount();

  serve({ "GET /api/hub": () => [500, { detail: "Internal error" }] });
  const failed = app(HubDigest, "/").page;
  await flushPromises();
  expect(failed.find("section").exists()).toBe(false);
  expect(s.error).toBe("");
});

it("只有管理員看得到重設整合資料；確認後才送出並重新載入，失敗原因顯示在頁面上", async () => {
  let resets = 0;
  serve({
    "GET /api/hub": () => [200, hub()],
    "POST /api/hub/reset": () =>
      resets++
        ? [409, { detail: "Integration not connected" }]
        : [
            200,
            {
              reset: true,
              removed: { salesforce: 2, confluence: 1, jira: 1, github: 1 },
            },
          ],
  });
  const posted = () =>
    calls.filter((x) => x.method === "POST" && x.url === "/api/hub/reset");
  const s = useStore();
  s.en = false;
  s.me = { role: "PM" };
  const pm = app(Integrations).page;
  await flushPromises();
  expect(pm.findAll(".hubSync").length).toBeGreaterThan(0);
  expect(pm.find(".hubReset").exists()).toBe(false);
  pm.unmount();

  s.me = { role: "Admin" };
  const { page } = app(Integrations);
  await flushPromises();
  expect(page.get(".hubReset").text()).toBe("重設整合資料");
  await page.get(".hubReset").trigger("click");
  expect(page.get("dialog").text()).toContain("已轉成需求的項目會保留");
  await page.findAll("dialog .actions button")[0].trigger("click");
  expect(page.find("dialog").exists()).toBe(false);
  expect(posted()).toHaveLength(0);

  await page.get(".hubReset").trigger("click");
  await page.get("dialog .hubDanger").trigger("click");
  await flushPromises();
  expect(posted()).toHaveLength(1);
  const reset = calls.indexOf(posted()[0]);
  expect(calls.slice(reset + 1)).toEqual([{ url: "/api/hub", method: "GET" }]);
  expect(s.notice).toBe("已重設整合資料");
  expect(page.find("dialog").exists()).toBe(false);
  expect(page.find(".hubResetError").exists()).toBe(false);

  await page.get(".hubReset").trigger("click");
  await page.get("dialog .hubDanger").trigger("click");
  await flushPromises();
  expect(posted()).toHaveLength(2);
  expect(page.find("dialog").exists()).toBe(false);
  expect(page.get(".hubResetError").text()).toBe("尚未連線此整合");
  expect(s.error).toBe("");
});
