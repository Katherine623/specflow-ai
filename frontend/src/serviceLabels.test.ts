import { createPinia, setActivePinia } from "pinia";
import { it, expect } from "vitest";
import { hasInternalTerm, useStore } from "./store";

it("內建工單、規則引擎與內部模式值都以正式用語顯示", () => {
  setActivePinia(createPinia());
  const s = useStore();
  s.en = false;
  expect(s.issueLabel("SPEC-202", "Mock")).toBe("SPEC-202");
  expect(s.issueLabel("MOCK-0042-3", "Mock")).toBe("SPEC-4203");
  expect(s.issueLabel("MOCK-0042-3", "Live")).toBe("MOCK-0042-3");
  expect(s.issueLabel("OPS-42", "Live")).toBe("OPS-42");
  expect(s.jiraTarget("Mock", "SPEC")).toContain("不會送至外部 Jira");
  expect(s.jiraTarget("Live", "OPS")).toBe("Jira · OPS");
  expect(s.connection("Mock")).toBe("未連線");
  expect(s.analysisSource("Mock")).toBe("SpecFlow 規則引擎");
  expect(s.analysisSource("Bedrock")).toContain("待驗證");
  expect(s.aiLabel({ provider: "Mock", model: "mock-rules-v2" })).toBe(
    "SpecFlow 規則引擎",
  );
  expect(s.aiLabel({ provider: "OpenAI", model: "gpt-x" })).toBe(
    "OpenAI · gpt-x",
  );
  expect(["Mock", "Live", "Manual"].map((x) => s.modeLabel(x))).toEqual([
    "內建",
    "外部連線",
    "手動",
  ]);
  expect(s.displayName("Demo · 營運報表")).toBe("營運報表");
  expect(s.displayName("Mock/wiki/13")).toBe("wiki/13");
  expect(s.tr("demo-load")).toBe("載入工作區內容");
  expect(s.message("Demo only")).toBe("此功能未在這個工作區啟用。");
  expect(s.message("Mock · Timeout")).toContain("請先對帳");
  expect(s.message("Unexpected mock failure")).toContain("無法完成");
  s.me = { jira: "Mock", jira_enabled: true };
  expect(s.jiraStatus()).toContain("已啟用");
  s.en = true;
  expect(s.issueLabel("MOCK-0002-2")).toBe("SPEC-202");
  expect(s.connection("Mock")).toBe("Not connected");
  expect(s.analysisSource("Mock")).toBe("SpecFlow rules engine");
  expect(s.analysisSource("Disabled")).toBe("Disabled");
  expect(s.message("Create a demo issue first")).toBe(
    "Create a Jira issue first.",
  );
  expect(s.tr("demo-repository")).toBe("Workspace repository connected");
  const shown = [
    s.modeLabel("Mock"),
    s.jiraTarget("Mock"),
    s.jiraStatus(),
    s.message("Mock only"),
    s.message("Demo only"),
    s.tr("demo-login"),
  ];
  expect(shown.filter(hasInternalTerm)).toEqual([]);
});
