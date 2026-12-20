import { createPinia, setActivePinia } from "pinia";
import { mount, flushPromises } from "@vue/test-utils";
import { beforeEach, expect, it, vi } from "vitest";
import {
  defaults,
  savedColumns,
  scenarios,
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
  expect(scenarios).toHaveLength(10);
});
it("keeps Done distinct from UAT and hides actions from viewers", async () => {
  const s = useStore();
  s.me = { role: "Viewer" };
  s.api = vi
    .fn()
    .mockResolvedValue({
      current: {
        issue_id: "i",
        jira_mode: "Mock",
        jira_key: "MOCK-1",
        jira_url: "/mock",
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
    global: { stubs: { RouterLink: true } },
  });
  await flushPromises();
  expect(panel.text()).toContain("UAT");
  expect(panel.text()).toContain("Done");
  expect(panel.find(".scenario").exists()).toBe(false);
  expect(panel.text()).not.toContain("立即同步");
  s.me = { role: "Admin" };
  await panel.vm.$nextTick();
  await panel.get('select[aria-label="Sync scenario"]').setValue("blocked");
  await panel.get(".primary").trigger("click");
  await flushPromises();
  expect(s.api).toHaveBeenLastCalledWith("/requirements/r/sync", "POST", {
    issue_id: "i",
    scenario: "blocked",
    reconcile: false,
  });
});
