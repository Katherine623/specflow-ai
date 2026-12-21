import { it, expect } from "vitest";
import { filterRecords, status } from "./data";
import { readFileSync } from "node:fs";
import type { Snapshot } from "./data";
const sample: Snapshot = JSON.parse(
  readFileSync("../backend/app/presentation.json", "utf8"),
);
const { records, weekly } = sample;
it("uses only the presentation examples, without account credentials or private identifiers", () => {
  expect(records).toHaveLength(3);
  expect(JSON.stringify({ records, weekly })).not.toMatch(
    /https?:|arn:aws|@|[a-f0-9]{8}-[a-f0-9]{4}-|password|token|secret|api_key/i,
  );
  expect(records.find((r) => r.proposal)?.signals).toEqual(["access", "time"]);
});
it("keeps delivery distinct from acceptance and filters actual records", () => {
  expect(filterRecords(records, "late", "marcus")).toHaveLength(1);
  expect(filterRecords(records, "progress", "")).toHaveLength(2);
  expect(filterRecords(records, "", "unknown")).toHaveLength(0);
  const done = filterRecords(records, "accept", "")[0];
  expect(done.jira_status).toBe("Done");
  expect(done.uat).toBe("Pending");
  expect(status(done, true)).toBe("Awaiting acceptance");
  expect(weekly.en).toContain("Weekly progress");
  expect(weekly.zh).toContain("專案週報");
});
