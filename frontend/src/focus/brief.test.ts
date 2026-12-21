import { expect, it } from "vitest";
import { primary } from "../rc/nav";
import {
  focusItems,
  progress,
  act,
  projectRiskImpact,
  riskImpact,
  riskItems,
  riskProjects,
} from "./brief";
it("keeps three daily destinations", () => {
  expect(primary.map((x) => x[0])).toEqual(["/", "/requirements", "/projects"]);
});
it("shows actionable work without counting completed or distant tasks", () => {
  expect(
    focusItems([
      { late: true },
      { action: "complete", risk: "High" },
      { progress: true },
      { confirm: true },
      { accept: true },
      { today: true },
    ]),
  ).toHaveLength(4);
  expect(act("accept", false)).toBe("安排驗收");
  expect(act("accept", true)).toBe("Plan acceptance");
});
it("distinguishes missing progress from zero", () => {
  expect(progress({ units: 0 })).toBeNull();
  expect(progress({ units: 3, finished: 0 })).toBe(0);
  expect(progress({ units: 3, finished: 1 })).toBe(33);
});

it("ranks open delivery risks and skips completed work", () => {
  const items = [
    { id: "low", risk: "Low", alerts: [] },
    { id: "blocked", risk: "High", blocked: true },
    { id: "late", risk: "High", late: true },
    { id: "decision", risk: "Medium", confirm: true },
    { id: "done", risk: "High", blocked: true, done: true },
  ];
  expect(riskItems(items).map((x) => x.id)).toEqual([
    "blocked",
    "late",
    "decision",
  ]);
  expect(riskImpact(items[1], false)).toContain("後續工作無法繼續");
  expect(riskImpact(items[3], true)).toContain("decision is still open");
});

it("shows projects separately from their daily work items", () => {
  const projects = [
    { name: "Low", risk: "Low", waiting: 0 },
    { name: "Blocked", risk: "High", reason: "blocked", waiting: 0 },
    { name: "Review", risk: "Medium", waiting: 1 },
    { name: "Late", risk: "High", late: true, waiting: 0 },
  ];
  expect(riskProjects(projects).map((x) => x.name)).toEqual([
    "Blocked",
    "Late",
    "Review",
  ]);
  expect(projectRiskImpact(projects[1], false)).toContain("後續工作可能必須等待");
});
