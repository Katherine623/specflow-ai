import { flushPromises, mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { afterEach, beforeAll, beforeEach, expect, it, vi } from "vitest";
import { createMemoryHistory, createRouter } from "vue-router";
import { useStore } from "./store";
import Settings from "./Settings.vue";

type Call = { url: string; method: string };
let calls: Call[] = [];
let members: Record<string, unknown>[] = [];
function serve() {
  calls = [];
  members = [
    { id: "m1", name: "Ann Lee", role: "Admin" },
    { id: "m2", name: "Ben Wu", role: "Engineer", pending: true },
    { id: "m3", name: "Cleo Lin", role: "Viewer", disabled: true },
  ];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, init: RequestInit = {}) => {
      const method = init.method || "GET";
      calls.push({ url, method });
      let body: unknown = { detail: "Not found" },
        status = 404;
      if (method === "GET" && url === "/api/members") {
        status = 200;
        body = members;
      } else if (method === "POST" && url === "/api/members/m2/invite") {
        status = 200;
        body = { token: "invite-2" };
      } else if (method === "DELETE" && url === "/api/members/m2") {
        members = members.map((x) =>
          x.id === "m2" ? { ...x, disabled: true, pending: false } : x,
        );
        status = 200;
        body = { ok: true };
      }
      return new Response(JSON.stringify(body), {
        status,
        headers: { "content-type": "application/json" },
      });
    }),
  );
}
beforeAll(() => {
  HTMLDialogElement.prototype.showModal ??= function (this: HTMLDialogElement) {
    this.setAttribute("open", "");
  };
});
beforeEach(() => setActivePinia(createPinia()));
afterEach(() => vi.unstubAllGlobals());

it("管理員可重新產生待啟用成員的邀請碼，並在確認後停用成員", async () => {
  serve();
  const s = useStore();
  s.en = false;
  s.me = { id: "m1", name: "Ann Lee", role: "Admin", org: "Acme", ai: "Mock" };
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [{ path: "/:p(.*)*", component: { template: "<div />" } }],
  });
  const page = mount(Settings, { global: { plugins: [router] } });
  await flushPromises();
  expect(page.text()).toContain("SpecFlow 規則引擎");
  const rows = page.findAll(".member");
  expect(rows).toHaveLength(3);
  expect(rows[0].find("select").attributes("disabled")).toBeDefined();
  expect(rows[1].text()).toContain("待啟用");
  expect(rows[2].text()).toContain("已停用");
  expect(rows[2].get("select").attributes("disabled")).toBeDefined();
  expect(rows[2].findAll("button")).toHaveLength(0);
  expect(rows[0].findAll("button")).toHaveLength(0);

  const regenerate = rows[1]
    .findAll("button")
    .find((x) => x.text().includes("重新產生邀請碼"))!;
  await regenerate.trigger("click");
  await flushPromises();
  expect(page.get("[data-testid=invite]").text()).toBe("invite-2");
  expect(page.text()).toContain("Ben Wu 的邀請碼只顯示一次");

  await rows[1]
    .findAll("button")
    .find((x) => x.text().includes("停用"))!
    .trigger("click");
  expect(calls.some((x) => x.method === "DELETE")).toBe(false);
  const dialog = page.get("dialog");
  expect(dialog.text()).toContain("Ben Wu");
  await dialog
    .findAll("button")
    .find((x) => x.text() === "確認停用")!
    .trigger("click");
  await flushPromises();
  expect(calls).toContainEqual({ url: "/api/members/m2", method: "DELETE" });
  expect(page.find("dialog").exists()).toBe(false);
  expect(page.findAll(".member")[1].text()).toContain("已停用");
  expect(page.find("[data-testid=invite]").exists()).toBe(false);
});
