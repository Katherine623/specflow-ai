import { expect, it } from "vitest";
import { primary } from "../rc/nav";
import { focusItems, progress, act } from "./brief";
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
