import { mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { expect, it } from "vitest";
import { createMemoryHistory, createRouter } from "vue-router";
import { useStore } from "./store";
import PublicShell from "./PublicShell.vue";
import { menu } from "./rc/nav";

it("explains public preview access without exposing workspace data", async () => {
  setActivePinia(createPinia());
  const s = useStore();
  s.en = false;
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: "/", component: PublicShell },
      { path: "/login", component: PublicShell },
    ],
  });
  await router.push("/");
  const page = mount(PublicShell, {
    global: {
      plugins: [router],
      stubs: {
        Nav: true,
        RouterLink: {
          props: ["to"],
          template: "<a :data-to=\"to\"><slot /></a>",
        },
      },
    },
  });
  expect(page.text()).toContain("公開預覽模式");
  expect(page.text()).toContain("登入工作區");
  expect(page.text()).toContain("登入後才會載入你的工作區資料");
  expect(page.findAll("button.publicLogin")).toHaveLength(1);
  // 公開預覽只保留三個主要功能，不列出次要頁面。
  expect(page.find(".publicPageNav").exists()).toBe(false);
  const secondary: string[] = menu
    .map(([path]) => String(path))
    .filter((path) => !["/", "/requirements", "/projects"].includes(path));
  expect(
    page
      .findAll("[data-to]")
      .filter((link) => secondary.includes(String(link.attributes("data-to")))),
  ).toHaveLength(0);
  expect(page.findAll("strong").map((node) => node.text())).toContain("—");

  await page.get(".publicLogin").trigger("click");
  await new Promise((resolve) => setTimeout(resolve, 0));
  expect(router.currentRoute.value.fullPath).toBe("/login?auth=1");
  expect(page.text()).not.toContain("Northline Systems");
});
