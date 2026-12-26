import { mount, flushPromises } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { beforeAll, expect, it, vi } from "vitest";
import { createMemoryHistory, createRouter } from "vue-router";
import { useStore } from "../store";
import Assistant from "./Assistant.vue";

beforeAll(() => {
  HTMLDialogElement.prototype.showModal ??= function (this: HTMLDialogElement) {
    this.setAttribute("open", "");
  };
});

it("只有專案經理與管理員看得到交由外部模型選擇查詢方式的選項", async () => {
  setActivePinia(createPinia());
  const s = useStore();
  s.en = false;
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [{ path: "/:p(.*)*", component: { template: "<div />" } }],
  });
  const consent = "同意由外部模型挑選查詢工具";
  for (const [role, visible] of [
    ["Viewer", false],
    ["Engineer", false],
    ["PM", true],
    ["Admin", true],
  ] as const) {
    s.me = { id: "m1", name: "Ann Lee", role, copilot_model: true };
    const page = mount(Assistant, {
      props: { weekly: false },
      global: {
        plugins: [router],
        stubs: {
          CopilotTools: {
            template: "<div/>",
            methods: { resetForQuestion: () => true },
          },
          BedrockAdvice: {
            template: "<div/>",
            methods: { reset: () => undefined },
          },
        },
      },
    });
    expect(page.text().includes(consent)).toBe(visible);
    page.unmount();
  }
});

it("快速提問會保留查詢結果且不呼叫付費模型", async () => {
  setActivePinia(createPinia());
  const s = useStore();
  s.me = { id: "1", name: "Alex", role: "PM", owner_bedrock: true };
  const api = vi
    .spyOn(s, "api")
    .mockResolvedValue({ conclusion: "Eric · SSO", sources: [] });
  const router = createRouter({ history: createMemoryHistory(), routes: [] });
  const page = mount(Assistant, {
    props: { weekly: false },
    global: {
      plugins: [router],
      stubs: {
        CopilotTools: {
          template: "<div/>",
          methods: { resetForQuestion: () => true },
        },
        BedrockAdvice: {
          template: "<div/>",
          methods: { reset: () => undefined },
        },
      },
    },
  });
  await page.get(".evidencePrompts button").trigger("click");
  await flushPromises();
  expect(api).toHaveBeenCalledWith(
    "/copilot",
    "POST",
    expect.objectContaining({ use_model: false }),
  );
  expect(page.text()).toContain("Eric · SSO");
  page.unmount();
});
