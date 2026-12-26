import { test, expect, type Page } from "@playwright/test";
import { delayFlow } from "./delivery";
test.beforeEach(async ({ page }) => page.setDefaultTimeout(12000));
const rawEnum =
  /\b(Critical|High|Medium|Low|Approved|Rejected|Pending|Passed|Failed|Open|Closed|Draft|In Progress|Done|Monitoring|Risk)\b/;
const btn = (p: Page, name: string) =>
  p.getByRole("button", { name, exact: true });
const submit = async (p: Page, name: string, path: string) => {
  const res = p.waitForResponse(
    (r) => r.url().includes(path) && r.request().method() !== "GET",
  );
  await btn(p, name).click();
  expect((await res).status()).toBe(200);
  await expect(p.locator(".rc fieldset")).toBeEnabled();
};
test("S9–13 S19–20 • delegated access, failed CI, confirmed fix, retest and actual sign-off", async ({
  page: p,
}) => {
  test.setTimeout(150000);
  await p.goto("/demo");
  await btn(p, "載入旗艦案例").click();
  await p.getByRole("link", { name: /1 · 需求與 AI/ }).click();
  await btn(p, "AI 分析").click();
  await p
    .getByLabel("Answer Q-1", { exact: true })
    .fill("代理主管限本人部門，授權七天到期後一律拒絕。");
  await btn(p, "依答覆重新分析").click();
  await p.locator("dialog .primary").click();
  await expect(p.locator(".review .badge")).toHaveText("待審核");
  const rid = p.url().split("/requirements/")[1].split("?")[0];
  const go = async (path: string) => {
    await p.goto("/" + path + "?rid=" + rid);
    await expect(p.locator(".rc fieldset")).toBeEnabled();
  };
  await go("impact");
  await expect(p.locator(".cards")).toContainText("GET /reports/delegated");
  await p.goto("/requirements/" + rid);
  for (const [button, status] of [
    ["核准需求", "已核准"],
    ["建立 Jira 議題", "已建單"],
  ]) {
    await btn(p, button).click();
    await p.locator("dialog .primary").click();
    await expect(p.locator(".review .badge")).toHaveText(status);
  }
  const project = await delayFlow(p, rid);
  await go("github");
  await submit(p, "連結工作區儲存庫", "/repository");
  await submit(p, "確認關聯", "/links/");
  await go("ci");
  await expect(p.locator("tbody").first()).toContainText("失敗");
  await go("tests");
  await submit(p, "產生測試草稿", "/quality/plans");
  await submit(p, "確認納入計畫 (6)", "/quality/confirm");
  async function execute(n: number, status: string) {
    await btn(p, "執行").nth(n).click();
    await p.getByLabel("Test status").selectOption(status);
    await p
      .getByLabel("實際結果")
      .fill(status === "Failed" ? "七天後仍有權限" : "已按預期限制權限");
    await p.getByLabel("證據", { exact: true }).fill("測試紀錄 QA-" + n);
    await submit(p, "記錄執行", "/quality/run");
  }
  await execute(1, "Passed");
  await execute(2, "Blocked");
  await expect(p.locator(".metrics")).toContainText("1 / 6");
  await expect(p.locator(".metrics")).toContainText("受阻 1");
  await execute(0, "Failed");
  await go("github");
  await p.getByLabel("Git scenario").selectOption("fixed");
  await submit(p, "同步儲存庫", "/sync");
  await submit(p, "確認關聯", "/links/");
  await go("ci");
  await expect(p.locator("tbody tr").first()).toContainText("成功");
  await go("defects");
  await submit(p, "要求複測", "/retest");
  await go("tests");
  for (let n = 0; n < 6; n++) await execute(n, "Passed");
  await expect(p.locator(".metrics")).toContainText("100%");
  await go("trace");
  await expect(p.locator("tbody").first()).toContainText("通過");
  await p.goto("/requirements/" + rid);
  await btn(p, "查看完整規格").click();
  await p.getByRole("tab", { name: "Jira 交付" }).click();
  // 工單完成的情境由 API 準備；畫面上只提供正式的同步操作。
  const headers = {
    Authorization: "Bearer " + (await p.evaluate(() => sessionStorage.token)),
  };
  const delivery = await (
    await p.request.get("/api/requirements/" + rid + "/delivery", { headers })
  ).json();
  const synced = await p.request.post("/api/requirements/" + rid + "/sync", {
    headers,
    data: { issue_id: delivery.current.issue_id, scenario: "done" },
  });
  expect(synced.status()).toBe(200);
  await expect(p.getByLabel("Sync scenario")).toHaveCount(0);
  await btn(p, "重讀快照").click();
  await expect(p.locator(".ticketHead")).toContainText("已完成");
  await go("uat");
  await expect(p.locator(".metrics")).toContainText("等待確認");
  await expect(btn(p, "確認記錄發版")).toHaveCount(0);
  await expect(p.locator(".nextCheck a")).toHaveAttribute(
    "href",
    /\/sit\?rid=/,
  );
  await p.getByLabel("Decision", { exact: true }).selectOption("Rejected");
  await expect(p.locator(".nextCheck")).toHaveCount(0);
  await expect(p.getByLabel("退回原因")).toBeVisible();
  for (const phase of ["sit", "uat"]) {
    await go(phase);
    await expect(p.locator(".nextCheck")).toHaveCount(0);
    await p.getByLabel("意見", { exact: true }).fill("驗收通過");
    await p.getByLabel("證據", { exact: true }).fill("驗收紀錄 " + phase);
    await p.getByRole("checkbox").check();
    await submit(p, "簽核 " + phase.toUpperCase(), "/quality/sign");
    await expect(p.locator("tbody")).toContainText("Alex Chen");
  }
  await expect(p.locator(".metrics")).toContainText("等待確認");
  await expect(btn(p, "確認記錄發版")).toHaveCount(0);
  await p.goto(project + "&view=readiness");
  await expect(p.locator(".readinessItem.pending")).toHaveCount(1);
  if (process.env.SF_CAPTURE)
    await p.screenshot({
      path: "../docs/screenshots/delivery/pending.png",
      fullPage: true,
    });
  await p.locator(".readinessItem.pending").getByRole("button").click();
  await p.getByLabel("Rollback 方案已確認").check();
  await btn(p, "儲存計畫").click();
  await expect(p.locator(".readinessSummary.ready")).toContainText("可以發布");
  if (process.env.SF_CAPTURE) {
    await expect(p.locator(".toast")).toHaveCount(0);
    await p.screenshot({
      path: "../docs/screenshots/delivery/ready.png",
      fullPage: true,
    });
  }
  await go("uat");
  await expect(p.locator(".metrics")).toContainText("可以發布");
  await p.getByLabel("Release", { exact: true }).fill("v1.0.0");
  await submit(p, "確認記錄發版", "/quality/release");
  await p.goto(project);
  await btn(p, "AI 助手").click();
  await btn(p, "產生中英文週報").click();
  await expect(p.locator(".weekPane pre")).toContainText("下週優先行動");
  await go("trace");
  await p.getByLabel("RTM version").selectOption({ index: 1 });
  await expect(p.locator(".rc fieldset")).toBeEnabled();
  const earlier = await p
    .getByLabel("RTM version")
    .locator("option:checked")
    .innerText();
  await expect(p.locator(".rcGrid tbody").first()).toContainText(
    "· " + earlier,
  );
  await expect(p.locator(".rcGrid tbody")).not.toContainText(/mock|demo/i);
  await go("reports");
  await expect(p.locator(".rcGrid")).toContainText("代理主管");
  const download = p.waitForEvent("download");
  await btn(p, "Excel").click();
  expect((await download).suggestedFilename()).toMatch(/xlsx/);
  await p.goto("/demo");
  await submit(p, "建立獨立副本", "/demo/delegate");
  await p.getByRole("link", { name: /1 · 需求與 AI/ }).click();
  await expect(p.locator(".review .badge")).toHaveText("草稿");
  expect(p.url()).not.toContain(rid);
});
test("S14–16 • CRM, knowledge and meeting authorization", async ({
  page: p,
}) => {
  await p.goto("/crm");
  await submit(p, "同步客戶案件", "/crm/sync");
  await submit(p, "確認轉為需求", "/draft");
  await expect(p.locator("tbody")).toContainText("查看需求");
  await p.goto("/knowledge");
  await submit(p, "匯入頁面", "/knowledge/confluence");
  await p.getByLabel("Knowledge search").fill("代理主管下載報表有效期七天");
  await btn(p, "檢索與問答").click();
  await expect(p.locator(".rc")).toContainText("可能衝突");
  await p.goto("/meetings");
  await expect(p.getByLabel("Meeting source")).toHaveCount(0);
  const title = "代理權限確認會議 " + Date.now();
  await p.getByLabel("Meeting title").fill(title);
  await p
    .locator(".rc form textarea")
    .fill(
      "決議：代理主管可下載所屬部門報表。\n待辦：確認代理期限與跨部門限制。負責人：Alex Chen",
    );
  await submit(p, "整理會議", "/meetings");
  const meeting = p.locator("article").filter({ hasText: title });
  await expect(meeting).toContainText("期限待確認");
  await expect(
    meeting.getByRole("button", { name: "建立需求草稿" }),
  ).toBeDisabled();
  await meeting.getByRole("checkbox").check();
  const drafted = p.waitForResponse(
    (r) => r.url().includes("/draft") && r.request().method() !== "GET",
  );
  await meeting.getByRole("button", { name: "建立需求草稿" }).click();
  expect((await drafted).status()).toBe(200);
});
test("S17–20 • risks and tools, dark mode, responsive navigation, viewer", async ({
  page: p,
}) => {
  await p.goto("/demo");
  await btn(p, "載入旗艦案例").click();
  await p.goto("/risks");
  await p.getByLabel("Requirement", { exact: true }).selectOption({ index: 1 });
  for (const [k, v] of [
    ["標題", "上游延遲"],
    ["緩解方式", "與工程主管確認"],
    ["證據", "會議紀錄 #7"],
  ])
    await p.getByLabel(k, { exact: true }).fill(v);
  await submit(p, "儲存 RAID", "/risks");
  await expect(p.locator("main")).toContainText("上游延遲");
  // 中文介面不顯示原始英文的等級、狀態與類別。
  const raid = p
    .locator(".rcGrid")
    .last()
    .locator("tbody tr")
    .filter({ hasText: "上游延遲" });
  await expect(raid).toContainText("風險");
  await expect(raid).toContainText("未結");
  await expect(p.locator("main")).not.toContainText(rawEnum);
  await p.goto("/copilot");
  await btn(p, "今天最該處理哪些風險？").click();
  await expect(
    p.locator("main code").filter({ hasText: "get_open_risks" }),
  ).toBeHidden();
  await p.getByText("查詢方式", { exact: true }).click();
  await expect(
    p.locator("main code").filter({ hasText: "get_open_risks" }),
  ).toBeVisible();
  await btn(p, "Profile").click();
  await btn(p, "Theme").click();
  await p.keyboard.press("Escape");
  await btn(p, "Language").click();
  await expect(p.locator("html")).toHaveClass(/dark/);
  await expect(p.locator("html")).toHaveAttribute("lang", "en");
  await p.goto("/advanced");
  await p.getByRole("searchbox", { name: "Find a page" }).fill("report");
  await p.getByRole("link", { name: /Executive reports/ }).click();
  await expect(p.locator(".metrics")).toBeVisible();
  for (const width of [820, 390]) {
    await p.setViewportSize({ width, height: 940 });
    expect(
      await p.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    ).toBeTruthy();
  }
  await btn(p, "Profile").click();
  await p.locator(".switchWorkspace summary").click();
  await p
    .locator("dialog .option")
    .filter({ hasText: "Northline Systems" })
    .filter({ hasText: "Viewer" })
    .click();
  await expect(p.locator(".profile")).toContainText("Viewer");
  await p.goto("/audit");
  await expect(p.locator("main")).toContainText("Access denied");
  await p.goto("/tests");
  await expect(p.locator("main h1")).toHaveText("Test management");
  await expect(btn(p, "Generate drafts")).toHaveCount(0);
});

test("S11 S19 • report filters, PDF, RTM exports and no data", async ({
  page: p,
}) => {
  await p.goto("/demo");
  const card = p.locator("article").filter({ hasText: "財務報表匯出修正" });
  await card.getByRole("button").click();
  await expect(p.locator(".jump")).toBeVisible();
  await p.goto("/reports");
  const apply = async () => {
    const res = p.waitForResponse(
      (r) =>
        r.url().includes("/api/reports?") && r.request().method() === "GET",
    );
    await btn(p, "套用").click();
    expect((await res).status()).toBe(200);
    await expect(p.locator(".rc fieldset")).toBeEnabled();
  };
  await p
    .locator(".rc form select")
    .first()
    .selectOption({ label: "財務匯出服務" });
  await expect(btn(p, "Excel")).toBeDisabled();
  await expect(btn(p, "列印 / PDF")).toBeDisabled();
  await apply();
  await expect(btn(p, "Excel")).toBeEnabled();
  await expect(p.locator(".metrics > div:visible")).toHaveCount(4);
  await btn(p, "查看交付、測試及 AI 用量").click();
  await expect(p.locator(".metrics > div:visible")).toHaveCount(16);
  await expect(p.locator(".rcGrid tbody tr")).toHaveCount(1);
  await expect(p.locator(".rcGrid tbody")).toContainText("財務報表匯出修正");
  await expect(p.locator("main")).not.toContainText(rawEnum);
  await p.emulateMedia({ media: "print" });
  await expect(p.locator(".printOnly")).toBeVisible();
  await expect(p.locator(".printOnly")).toContainText("財務報表匯出修正");
  const pdf = await p.pdf({ format: "A4", printBackground: true });
  expect(pdf.subarray(0, 5).toString()).toBe("%PDF-");
  await p.emulateMedia({ media: "screen" });
  await p.locator(".rcGrid a").first().click();
  await expect(p).toHaveURL(/trace\?rid=/);
  for (const format of ["CSV", "XLSX"]) {
    const save = p.waitForEvent("download");
    await btn(p, format).click();
    expect((await save).suggestedFilename()).toBe(
      "RTM." + format.toLowerCase(),
    );
  }
  await p.goto("/reports");
  await p.locator(".rc form input[type=date]").last().fill("2000-01-01");
  await apply();
  await expect(p.locator(".rcGrid .empty")).toBeVisible();
  await expect(p.locator(".metrics")).toContainText("N/A");
});
