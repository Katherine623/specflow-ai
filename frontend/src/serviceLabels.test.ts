import { createPinia, setActivePinia } from "pinia";
import { it, expect } from "vitest";
import { useStore } from "./store";

it("工作區工單使用可讀編號，保留真實 Jira 鍵與未連線資訊", () => {
  setActivePinia(createPinia());
  const s = useStore();
  s.en = false;
  expect(s.issueLabel("MOCK-0042-3", "Mock")).toBe("工作區工單 #0042-3");
  expect(s.issueLabel("MOCK-0042-3", "Live")).toBe("MOCK-0042-3");
  expect(s.issueSearch(s.issueLabel("MOCK-0042-3"))).toBe("MOCK-0042-3");
  expect(s.issueSearch("OPS-42")).toBe("OPS-42");
  expect(s.issueSearch("MOCK-0042-3")).toBe("MOCK-0042-3");
  expect(s.issueLabel("MOCK-42")).toBe("MOCK-42");
  expect(s.issueLabel("OPS-42")).toBe("OPS-42");
  expect(s.jiraTarget("Mock", "DEMO")).toContain("不會送至 Jira");
  expect(s.jiraTarget("Live", "OPS")).toBe("Jira · OPS");
  expect(s.connection("Mock")).toBe("未連線");
  expect(s.analysisSource("Mock")).toContain("未連線");
  expect(s.analysisSource("Bedrock")).toContain("待驗證");
  s.en = true;
  expect(s.issueLabel("MOCK-0042-3")).toBe("Local issue #0042-3");
  expect(s.issueSearch(s.issueLabel("MOCK-0042-3"))).toBe("MOCK-0042-3");
  expect(s.connection("Mock")).toBe("Not connected");
  expect(s.analysisSource("Mock")).toContain("No AI model connected");
  expect(s.analysisSource("Disabled")).toBe("Disabled");
});
