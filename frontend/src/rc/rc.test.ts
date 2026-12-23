import { createPinia, setActivePinia } from "pinia";
import { mount } from "@vue/test-utils";
import { beforeEach, expect, it } from "vitest";
import { computed, ref } from "vue";
import { createMemoryHistory, createRouter } from "vue-router";
import { allowed, menu } from "./nav";
import { asText, pct, label, key } from "./shared";
import { useStore } from "../store";
import Grid from "./Grid.vue";
import Overview from "./Overview.vue";
beforeEach(() => setActivePinia(createPinia()));
it("separates read access, editors, administrators and demo navigation", () => {
  expect(allowed("/new", "Viewer", true)).toBe(false);
  expect(allowed("/demo", "Admin", false)).toBe(false);
  expect(allowed("/audit", "PM", true)).toBe(false);
  expect(allowed("/users", "Admin", false)).toBe(true);
  expect(new Set(menu.map((x) => x[0])).size).toBe(menu.length);
});
it("keeps missing evidence distinct from zero", () => {
  expect(pct(null)).toBe("N/A");
  expect(pct(0)).toBe("0%");
  expect(asText([])).toBe("—");
  expect(asText({ attempt: 2 })).toContain("attempt 2");
});
it("localizes evidence, risk and verification", () => {
  expect(label("Suggested", false)).toBe("候選");
  expect(label("missing_tests", true)).toBe("missing tests");
  expect(label("Unknown", false)).toBe("待確認");
});
it("sorts numeric values, filters, pages and escapes external input", async () => {
  const store = useStore();
  const grid = mount(Grid, {
    props: {
      rows: [
        { id: 21, code: "Alpha" },
        { id: 2, code: "<script>Bad" },
        { id: 9, code: "Beta" },
      ],
      cols: { id: "ID", code: "Title" },
      size: 2,
    },
  });
  await grid.get("th button").trigger("click");
  expect(grid.findAll("tbody tr")[0].text()).toContain("2");
  expect(grid.find("script").exists()).toBe(false);
  await grid.get('[aria-label="Next page"]').trigger("click");
  expect(grid.get("tbody").text()).toContain("Alpha");
  await grid.get("input").setValue("beta");
  expect(grid.findAll("tbody tr")).toHaveLength(1);
  await grid.get("input").setValue("nothing");
  store.en = true;
  await grid.vm.$nextTick();
  expect(grid.text()).toContain("No matching records");
});
it("AI 評估以中文標籤顯示指標並並列無規則基準，不顯示原始鍵名", async () => {
  const store = useStore();
  store.en = false;
  const data = ref<Record<string, unknown>>({
    metrics: {
      Samples: 100,
      Precision: 0.95,
      LatencyMs: 0.2,
      TokenUsage: null,
    },
    groups: { analysis: 20, missing: 20 },
    per_group_exact: { analysis: 20, missing: 18 },
    baselines: { analysis: { name: "echo_sentences", exact: 12 } },
  });
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [{ path: "/:p(.*)*", component: { template: "<div />" } }],
  });
  const page = mount(Overview, {
    global: {
      plugins: [router],
      stubs: { RouterLink: true },
      provide: {
        [key as symbol]: {
          data,
          page: "evaluation",
          items: ref([]),
          run: async () => null,
          query: ref({}),
          url: computed(() => ""),
          appliedUrl: ref(""),
          fetchData: async () => {},
        },
      },
    },
  });
  const text = page.text();
  for (const shown of ["評估筆數", "精確率", "95%", "延遲（ms）", "尚未評估"])
    expect(text).toContain(shown);
  expect(text).not.toMatch(/Samples|Precision|LatencyMs|echo_sentences/);
  const rows = page.findAll(".evaluationGroups tbody tr").map((x) => x.text());
  expect(rows[0]).toBe("需求分析202012");
  expect(rows[1]).toBe("資訊缺口2018—");
});
