import { mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { expect, it } from "vitest";
import { createMemoryHistory, createRouter } from "vue-router";
import { useStore } from "./store";
import PublicShell from "./PublicShell.vue";

it("explains public preview access without exposing workspace data", () => {
  setActivePinia(createPinia());
  const s = useStore();
  s.en = false;
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [{ path: "/", component: PublicShell }],
  });
  const page = mount(PublicShell, {
    global: {
      plugins: [router],
      stubs: {
        Nav: true,
        RouterLink: { template: "<a><slot /></a>" },
      },
    },
  });
  expect(page.text()).toContain("公開預覽模式");
  expect(page.text()).toContain("登入工作區");
  expect(page.text()).toContain("登入後才會載入你的工作區資料");
});
