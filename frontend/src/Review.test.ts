import { flushPromises, mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { afterEach, beforeAll, beforeEach, expect, it, vi } from "vitest";
import { createMemoryHistory, createRouter } from "vue-router";
import { useStore } from "./store";
import Review from "./Review.vue";

const doc = (original: string, revision: number) => ({
  id: "r1",
  number: 7,
  version: 1,
  revision,
  status: "Draft",
  owner: "Ann Lee",
  input: {
    title: "報表下載",
    customer: "澄光零售",
    project: "營運報表",
    source: "Email",
    original,
    delivery: null,
  },
  result: null,
  ai: null,
  issue: null,
  error: null,
  history: [],
  feedback: [],
  events: [],
});
let puts: unknown[] = [];
beforeAll(() => {
  HTMLDialogElement.prototype.showModal ??= function (this: HTMLDialogElement) {
    this.setAttribute("open", "");
  };
});
beforeEach(() => {
  setActivePinia(createPinia());
  puts = [];
  let saved = doc("主管需要下載部門報表。", 3);
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, init: RequestInit = {}) => {
      const method = init.method || "GET";
      let status = 200,
        body: unknown = saved;
      if (url === "/api/examples") body = [];
      else if (method === "PUT") {
        const sent = JSON.parse(String(init.body));
        puts.push(sent);
        if (puts.length === 1) {
          status = 409;
          body = { detail: "Conflict. Please refresh." };
        } else {
          saved = doc(sent.original, 4);
          body = saved;
        }
      }
      return new Response(JSON.stringify(body), {
        status,
        headers: { "content-type": "application/json" },
      });
    }),
  );
});
afterEach(() => vi.unstubAllGlobals());

it("編輯原始需求儲存失敗時保留對話框與輸入內容，重試成功才關閉", async () => {
  const s = useStore();
  s.en = false;
  s.me = { id: "m1", name: "Ann Lee", role: "PM" };
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: "/requirements/:id", component: Review },
      { path: "/:p(.*)*", component: { template: "<div />" } },
    ],
  });
  await router.push("/requirements/r1");
  // 透過 RouterView 掛載，讓頁面的離開確認守衛正常註冊。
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
  await page.get('button[aria-label="Edit original"]').trigger("click");
  await flushPromises();
  const edited = "主管需要下載部門報表，並限制代理人七天內使用。";
  await page.get("dialog textarea[name=original]").setValue(edited);
  const confirm = () =>
    page
      .findAll("dialog button")
      .find((x) => x.text() === "確認")!
      .trigger("click");
  await confirm();
  await flushPromises();
  expect(puts).toHaveLength(1);
  expect(page.find("dialog").exists()).toBe(true);
  expect(
    (page.get("dialog textarea[name=original]").element as HTMLTextAreaElement)
      .value,
  ).toBe(edited);
  expect(page.get("dialog [role=alert]").text()).toBe(
    "資料已異動，請重新整理。",
  );
  expect(s.error).toBe("");
  await confirm();
  await flushPromises();
  expect(puts).toHaveLength(2);
  expect(puts[1]).toMatchObject({ original: edited, revision: 3 });
  expect(page.find("dialog").exists()).toBe(false);
  expect(page.get(".quote").text()).toBe(edited);
  page.unmount();
});

it("整合中心的連結帶 ?tab=delivery 時直接開啟 Jira 交付分頁", async () => {
  const s = useStore();
  s.en = false;
  s.me = { id: "m1", name: "Ann Lee", role: "Viewer" };
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: "/requirements/:id", component: Review },
      { path: "/:p(.*)*", component: { template: "<div />" } },
    ],
  });
  await router.push("/requirements/r1?tab=delivery&issue=i9");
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
  const panel = page.findComponent({ name: "DeliveryPanel" });
  expect(panel.exists()).toBe(true);
  expect(panel.props()).toMatchObject({ rid: "r1", issueId: "i9" });
  const selected = page.findAll('[role="tab"][aria-selected="true"]');
  expect(selected.map((x) => x.text())).toEqual(["Jira 交付"]);
  page.unmount();
});
