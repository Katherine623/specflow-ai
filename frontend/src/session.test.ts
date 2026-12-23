import { flushPromises, mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { afterEach, beforeAll, beforeEach, expect, it, vi } from "vitest";
import { createMemoryHistory, createRouter } from "vue-router";
import { useStore } from "./store";
import App from "./App.vue";
import Access from "./rc/Access.vue";

type Call = { url: string; method: string; auth?: string; body?: unknown };
type Reply = [number, unknown] | "offline";

let calls: Call[] = [];
function serve(routes: Record<string, () => Reply>) {
  calls = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, init: RequestInit = {}) => {
      const headers = (init.headers || {}) as Record<string, string>;
      const call: Call = {
        url,
        method: init.method || "GET",
        auth: headers.Authorization,
        body: init.body ? JSON.parse(String(init.body)) : undefined,
      };
      calls.push(call);
      const reply = routes[call.method + " " + url]?.() || [
        404,
        { detail: "Not found" },
      ];
      if (reply === "offline") throw new TypeError("Failed to fetch");
      return new Response(JSON.stringify(reply[1]), {
        status: reply[0],
        headers: { "content-type": "application/json" },
      });
    }),
  );
}
const router = () =>
  createRouter({
    history: createMemoryHistory(),
    routes: [{ path: "/:pathMatch(.*)*", component: { template: "<div />" } }],
  });
beforeAll(() => {
  // jsdom 尚未實作 <dialog> 的 showModal。
  HTMLDialogElement.prototype.showModal ??= function (this: HTMLDialogElement) {
    this.setAttribute("open", "");
  };
});
beforeEach(() => {
  setActivePinia(createPinia());
  sessionStorage.clear();
});
afterEach(() => vi.unstubAllGlobals());

it("登入金鑰只用來換取工作階段，瀏覽器僅保存回傳的工作階段權杖", async () => {
  serve({
    "POST /api/access/token": () => [200, { token: "session-1" }],
    "GET /api/me": () => [200, { id: "m1", name: "Ann Lee", role: "Admin" }],
  });
  const s = useStore();
  s.en = false;
  const page = mount(Access, { global: { plugins: [router()] } });
  await page
    .findAll("button")
    .find((x) => x.text().includes("使用登入金鑰"))!
    .trigger("click");
  await page.get("input[name=code]").setValue("raw-key-123");
  await page.get("form").trigger("submit");
  await flushPromises();
  expect(calls[0]).toMatchObject({
    method: "POST",
    url: "/api/access/token",
    body: { token: "raw-key-123" },
  });
  expect(sessionStorage.getItem("token")).toBe("session-1");
  expect(calls.find((x) => x.url === "/api/me")?.auth).toBe("Bearer session-1");
  expect(calls.some((x) => x.auth?.includes("raw-key-123"))).toBe(false);
  expect(s.me?.name).toBe("Ann Lee");
});

it("登入金鑰無效時不保存任何權杖並清除輸入", async () => {
  serve({
    "POST /api/access/token": () => [401, { detail: "Invalid access token" }],
  });
  const s = useStore();
  s.en = false;
  const page = mount(Access, { global: { plugins: [router()] } });
  await page
    .findAll("button")
    .find((x) => x.text().includes("使用登入金鑰"))!
    .trigger("click");
  await page.get("input[name=code]").setValue("wrong-key");
  await page.get("form").trigger("submit");
  await flushPromises();
  expect(sessionStorage.getItem("token")).toBeNull();
  expect((page.get("input[name=code]").element as HTMLInputElement).value).toBe(
    "",
  );
  expect(s.error).toBe("登入金鑰無效或已失效。");
});

it("伺服器無法撤銷登入時，登出仍清除此分頁的權杖與使用者", async () => {
  sessionStorage.setItem("token", "session-9");
  serve({
    "GET /api/access": () => [200, {}],
    "GET /api/accounts": () => [200, []],
    "GET /api/me": () => [
      200,
      { id: "m1", name: "Ann Lee", role: "PM", org: "Acme" },
    ],
    "POST /api/logout": () => "offline",
  });
  const s = useStore();
  s.en = false;
  const page = mount(App, {
    global: {
      plugins: [router()],
      stubs: { RouterView: true, Nav: true, Assistant: true },
    },
  });
  await flushPromises();
  expect(s.me?.name).toBe("Ann Lee");
  await page.get(".profile").trigger("click");
  const signOut = page
    .findAll("dialog button")
    .find((x) => x.text() === "登出");
  expect(page.get("dialog").text()).toContain("整合中心");
  expect(page.get("dialog").text()).not.toContain("設定與進階功能");
  await signOut!.trigger("click");
  await flushPromises();
  expect(calls.some((x) => x.url === "/api/logout")).toBe(true);
  expect(sessionStorage.getItem("token")).toBeNull();
  expect(sessionStorage.getItem("signedOut")).toBe("1");
  expect(s.me).toBeNull();
  expect(s.error).toContain("已在此裝置登出");
});
