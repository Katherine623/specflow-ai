import { test, expect, type Page } from "@playwright/test";
const btn = (p: Page, name: string) =>
  p.getByRole("button", { name, exact: true });
const issueKey = /^[A-Z][A-Z0-9_]*-\d+(-\d+)?$/;
// 失敗與逾時等情境不在畫面上提供，改以 API 準備資料後再檢查畫面。
async function post(p: Page, path: string, data: object) {
  const headers = {
    Authorization: "Bearer " + (await p.evaluate(() => sessionStorage.token)),
  };
  const rid = new URL(p.url()).pathname.split("/requirements/")[1];
  const doc = await (
    await p.request.get("/api/requirements/" + rid, { headers })
  ).json();
  const res = await p.request.post("/api/requirements/" + rid + path, {
    headers,
    data: { revision: doc.revision, ...data },
  });
  expect(res.status(), await res.text()).toBe(200);
}
const confirm = async (p: Page) => {
  await p.locator("dialog .primary").click();
  await expect(p.locator("dialog")).toHaveCount(0);
};
async function start(p: Page, n = 1, draft = false) {
  await p.goto("/new");
  await expect(btn(p, "AI 分析需求")).toBeDisabled();
  await btn(p, "套用需求範本").click();
  await p
    .locator("dialog .option")
    .nth(n - 1)
    .click();
  await btn(p, draft ? "儲存草稿" : "AI 分析需求").click();
  await expect(p.locator(".review .badge")).toHaveText(
    draft ? "草稿" : "待釐清",
  );
}
async function answer(p: Page) {
  await btn(p, "套用建議答覆").click();
  await btn(p, "依答覆重新分析").click();
  await confirm(p);
  await expect(p.locator(".review .badge")).toHaveText("待審核");
}
async function approve(p: Page) {
  await btn(p, "核准需求").click();
  await confirm(p);
  await expect(p.locator(".review .badge")).toHaveText("已核准");
}
async function edit(p: Page) {
  await btn(p, "Edit summary").click();
  await p.getByLabel("SUM", { exact: true }).fill("主管匯出月報");
  await btn(p, "儲存草稿").click();
  await expect(p.locator("#summary")).toContainText("人工修改");
}
test("AC-001 002 003 004 005 006 007 008 009 014 016 017 018 019 020 • review and delivery", async ({
  page: p,
}) => {
  let submits = 0;
  p.on("request", (r) => {
    if (r.url().endsWith("/jira") && r.method() === "POST") submits++;
  });
  await start(p);
  await expect(btn(p, "核准需求")).toBeDisabled();
  await expect(btn(p, "建立 Jira 議題")).toBeDisabled();
  await expect(p.locator("#summary")).toContainText("推論");
  await expect(p.locator("#objective")).toContainText("待確認");
  await expect(p.locator(".blockitem")).toHaveCount(12);
  await edit(p);
  await p.reload();
  await expect(p.locator("#summary")).toContainText("主管匯出月報");
  await btn(p, "查看完整規格").click();
  await btn(p, "AI 原始輸出").click();
  await expect(p.locator("dialog")).not.toContainText("主管匯出月報");
  await btn(p, "Close").click();
  await btn(p, "歷史版本").click();
  await p.locator("dialog button").filter({ hasText: "v2" }).click();
  await expect(p.locator("dialog pre")).toContainText("下載所屬部門的報表");
  await btn(p, "Close").click();
  await answer(p);
  await approve(p);
  await edit(p);
  await expect(p.locator(".review .badge")).toHaveText("待審核");
  await approve(p);
  await btn(p, "建立 Jira 議題").click();
  await expect(p.locator("dialog pre")).toContainText("Given");
  await btn(p, "取消").click();
  expect(submits).toBe(0);
  await btn(p, "建立 Jira 議題").click();
  await p.locator("dialog .primary").dblclick();
  await expect(p.locator(".hint b")).toHaveText(issueKey);
  await expect(p.locator(".hint")).toContainText("內建工單");
  await expect(btn(p, "建立 Jira 議題")).toBeDisabled();
  expect(submits).toBe(1);
  await p.reload();
  await expect(p.locator(".hint b")).toHaveText(issueKey);
});
test("AC-010 011 015 • organizations, roles, KPI and filters", async ({
  page: p,
}) => {
  await start(p, 2, true);
  const url = p.url();
  await p.goto("/analytics");
  const token = await p.evaluate(() => sessionStorage.token);
  const headers = { Authorization: "Bearer " + token };
  const res = await (
    await p.request.get("/api/requirements", { headers })
  ).json();
  await expect(p.locator(".stat strong").first()).toHaveText(String(res.total));
  await p.getByRole("searchbox").fill("退款");
  await expect(p.locator("tbody tr").first()).toContainText("退款");
  await p.getByLabel("Status", { exact: true }).selectOption("Draft");
  await expect(p.locator("tbody tr").first()).toContainText("草稿");
  await btn(p, "Profile").click();
  await p.locator(".switchWorkspace summary").click();
  await p
    .locator("dialog .option")
    .filter({ hasText: "Northline Systems" })
    .filter({ hasText: "Viewer" })
    .click();
  await expect(p.locator(".profile")).toContainText("Viewer");
  await p.goto(url);
  await expect(p.locator(".review")).toBeVisible();
  await expect(btn(p, "AI 分析")).toHaveCount(0);
  await btn(p, "Profile").click();
  await p.locator(".switchWorkspace summary").click();
  await p
    .locator("dialog .option")
    .filter({ hasText: "Ternion Digital" })
    .filter({ hasText: "PM" })
    .click();
  await expect(p.locator(".org")).toContainText("Ternion Digital");
  await p.goto(url);
  await expect(p.getByRole("alert")).toContainText("找不到資料");
});
test("AC-012 013 • failure preservation and reconciliation", async ({
  page: p,
}) => {
  await start(p, 3, true);
  await expect(p.getByText(/模擬|Simulat/)).toHaveCount(0);
  await post(p, "/analyze", { answers: {}, simulate_failure: true });
  await p.reload();
  await expect(p.locator(".warn")).toContainText("原文已保存");
  await expect(p.locator(".quote")).toContainText("離職");
  await btn(p, "AI 分析").click();
  await answer(p);
  await approve(p);
  await btn(p, "建立 Jira 議題").click();
  await expect(p.locator("dialog")).toContainText("不會送至外部 Jira");
  await expect(p.locator("dialog select")).toHaveCount(0);
  await btn(p, "取消").click();
  await post(p, "/jira", { confirm: true, scenario: "timeout" });
  await p.reload();
  await expect(p.locator(".review .badge")).toHaveText("建單待確認");
  await expect(p.locator(".review")).toContainText("請先核對結果");
  await p.reload();
  await expect(btn(p, "建立 Jira 議題")).toBeDisabled();
  await btn(p, "對帳").click();
  await btn(p, "確認工作區未建單").click();
  await expect(p.locator("dialog")).toContainText("不會送至外部 Jira");
  await confirm(p);
  await expect(p.locator(".hint")).toContainText("1 次嘗試");
  await expect(btn(p, "建立 Jira 議題")).toBeEnabled();
});
for (const n of [2, 3, 4, 5]) {
  test("Template " + n + " through Jira", async ({ page: p }) => {
    await start(p, n);
    await answer(p);
    await approve(p);
    await btn(p, "建立 Jira 議題").click();
    await confirm(p);
    await expect(p.locator(".hint b")).toHaveText(issueKey);
  });
}
test("tablet language switch and administrator", async ({ page: p }) => {
  await p.setViewportSize({ width: 820, height: 1024 });
  await p.goto("/");
  await btn(p, "Language").click();
  await expect(p.locator("h1")).toHaveText(/(morning|afternoon|evening), Alex/);
  await p.goto("/analytics");
  await p.getByLabel("Distribution").selectOption("edits");
  await expect(p.locator(".plots")).toContainText("Human edits");
  await btn(p, "Profile").click();
  await p.locator(".switchWorkspace summary").click();
  await p
    .locator("dialog .option")
    .filter({ hasText: "Northline Systems" })
    .filter({ hasText: "Admin" })
    .click();
  await expect(p.locator(".profile")).toContainText("Admin");
  await p.goto("/settings");
  await expect(p.locator(".member")).toHaveCount(4);
  await btn(p, "Check issue settings").click();
  await expect(p.getByRole("alert")).toContainText(
    "No external Jira is connected",
  );
  expect(
    await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
  ).toBeTruthy();
});
