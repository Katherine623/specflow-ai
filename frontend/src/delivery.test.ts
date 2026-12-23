import { createPinia, setActivePinia } from "pinia";
import { mount, flushPromises } from "@vue/test-utils";
import { beforeEach, expect, it, vi } from "vitest";
import {
  analysisReason,
  defaults,
  savedColumns,
  timeline,
  term,
  stamp,
} from "./delivery";
import { useStore } from "./store";
import DeliveryPanel from "./DeliveryPanel.vue";
import ProgressPill from "./ProgressPill.vue";

beforeEach(() => setActivePinia(createPinia()));
it("uses safe defaults for corrupted or unrecognized column preferences", () => {
  expect(savedColumns(null)).toEqual(defaults);
  expect(savedColumns("{broken")).toEqual(defaults);
  expect(savedColumns('["title","due_date","bad"]')).toEqual([
    "title",
    "due_date",
  ]);
  expect(savedColumns("[]")).toEqual(defaults);
});
it("combines both timelines without mutating their sources", () => {
  const audit = [{ action: "Approved", created_at: "2026-03-02" }];
  const flow = timeline(audit, [
    { status: "Done", created_at: "2026-03-03" },
    { status: "In Progress", created_at: "2026-03-01" },
  ]);
  expect(flow.map((x) => x.type)).toEqual(["jira", "request", "jira"]);
  expect(audit[0]).not.toHaveProperty("type");
  expect(stamp(null)).toBe("—");
});
it("labels sync, status and risk independently", async () => {
  const store = useStore();
  const pill = mount(ProgressPill, {
    props: { kind: "sync", value: "rate_limited" },
  });
  expect(pill.text()).toBe("已限流");
  store.en = true;
  await pill.vm.$nextTick();
  expect(pill.text()).toBe("Rate limited");
  expect(term("High", false)).toBe("高");
  expect(term("demo-load", true)).toBe("Workspace content loaded");
  expect(term("demo-unknown", false)).toBe("系統事件");
  expect(stamp("2026-03-02T01:02:03Z")).toBe(stamp("2026-03-02T01:02:03"));
  expect(stamp("not a date")).toBe("—");
  expect(analysisReason("output_incomplete", false)).toBe("AI 輸出不完整");
  expect(analysisReason("criteria_format", true)).toContain(
    "Given / When / Then",
  );
  expect(analysisReason("new_code_from_backend", false)).toBe("分析未能完成");
  expect(analysisReason(null, true)).toBe("");
  expect(term("integration-sync", false)).toBe("整合同步");
});
it("keeps Done distinct from UAT and hides actions from viewers", async () => {
  const s = useStore();
  s.me = { role: "Viewer" };
  s.api = vi.fn().mockResolvedValue({
    current: {
      issue_id: "i",
      jira_mode: "Mock",
      jira_key: "SPEC-102",
      jira_url: "mock://local/browse/SPEC-102",
      jira_status: "Done",
      stage: "done",
      sync_state: "ok",
      risk: "Low",
    },
    enabled: true,
    items: [{}],
    runs: [],
    history: [],
    webhooks: [],
  });
  const panel = mount(DeliveryPanel, {
    props: { rid: "r" },
    global: {
      stubs: {
        RouterLink: {
          props: ["to"],
          template: '<a :data-to="to"><slot /></a>',
        },
      },
    },
  });
  await flushPromises();
  expect(panel.text()).toContain("UAT");
  expect(panel.text()).toContain("已完成");
  expect(panel.text()).not.toMatch(/\bDone\b/);
  expect(panel.text()).toContain("SPEC-102");
  expect(panel.text()).toContain("內建");
  // 內建工單的內部網址不可成為外部連結，改連到需求的交付頁。
  expect(panel.find('a[href^="mock:"]').exists()).toBe(false);
  expect(panel.get(".ticketHead a").attributes("data-to")).toBe(
    "/requirements/r?tab=delivery&issue=i",
  );
  expect(panel.find("select").exists()).toBe(false);
  expect(panel.text()).not.toContain("立即同步");
  s.me = { role: "Admin" };
  await panel.vm.$nextTick();
  expect(panel.find("select").exists()).toBe(false);
  await panel.get(".primary").trigger("click");
  await flushPromises();
  expect(s.api).toHaveBeenLastCalledWith("/requirements/r/sync", "POST", {
    issue_id: "i",
    reconcile: false,
  });
});
