import { expect, test } from "@playwright/test";
test("TPM daily workflow, four questions, project and bilingual report", async ({
  page: p,
}) => {
  await p.goto("/");
  await expect(p.locator(".focusNav a")).toHaveCount(3);
  await expect(p.locator(".focusCounts button")).toHaveCount(4);
  await expect(p.locator(".sampleLabel")).toHaveCount(0);
  const banned =
    /Demo|Mock|Sample|Simulat|Fake|Practice|Fictional|Dummy|模擬|虛構|練習|示範|範例|MVP/i;
  await expect(p.locator("body")).not.toContainText(banned);
  await p.locator(".profile").click();
  await expect(p.locator("dialog .sampleInfo")).toContainText("SpecFlow");
  await expect(p.locator("dialog")).not.toContainText(banned);
  await p.keyboard.press("Escape");
  await p.locator(".focusCounts .confirm").click();
  await expect(p.locator(".focusCounts .confirm")).toHaveAttribute(
    "aria-pressed",
    "true",
  );
  await p.getByRole("link", { name: "新增需求", exact: true }).click();
  await p.getByRole("button", { name: "套用需求範本" }).click();
  await p.locator("dialog .option").first().click();
  await p.getByRole("button", { name: "AI 分析需求", exact: true }).click();
  await expect(p.locator(".blockitem:visible")).toHaveCount(4);
  await p.getByRole("button", { name: "查看完整規格", exact: true }).click();
  await expect(p.locator(".blockitem:visible")).toHaveCount(12);
  await p.getByRole("link", { name: "專案追蹤", exact: true }).click();
  await p.locator(".projectName").first().click();
  await expect(p.locator(".projectDetail")).toBeVisible();
  await p.getByRole("button", { name: "AI 助手", exact: true }).click();
  await p.getByRole("button", { name: "產生中英文週報" }).click();
  await p.getByRole("button", { name: "中英並列" }).click();
  await expect(p.locator(".weekPane pre")).toContainText("Weekly progress");
  await expect(p.locator(".weekPane pre")).toContainText("專案週報");
  const downloading = p.waitForEvent("download");
  await p.getByRole("button", { name: "下載週報" }).click();
  expect((await downloading).suggestedFilename()).toContain("both.txt");
  await p.keyboard.press("Escape");
  await p.locator(".profile").click();
  const menu = p.locator("dialog .accountNav");
  await expect(menu.getByRole("link")).toHaveText(["設定", "整合中心"]);
  await expect(p.locator("dialog")).not.toContainText("設定與進階功能");
  await menu.getByRole("link", { name: "整合中心" }).click();
  await expect(p.locator("main h1")).toHaveText("整合中心");
  await expect(p.locator("body")).not.toContainText(banned);
  // 次要頁面不在選單中，但舊連結仍可開啟。
  await p.goto("/advanced");
  await expect(p.locator(".moreGrid a")).toHaveCount(3);
  await p.getByRole("button", { name: "查看所有工具" }).click();
  await expect(p.locator(".moreGrid")).toContainText("工作區資料");
  await expect(p.locator(".moreGrid")).not.toContainText("稽核紀錄");
});

test("失效的需求連結不可改選其他需求，也不能送出簽核", async ({ page }) => {
  await page.goto("/new");
  await page.getByRole("button", { name: "套用需求範本" }).click();
  await page.locator("dialog .option").first().click();
  await page.getByRole("button", { name: "AI 分析需求", exact: true }).click();
  await expect(page.locator(".blockitem:visible")).toHaveCount(4);
  const missing = "00000000-0000-4000-8000-000000000000";
  for (const area of [
    "uat",
    "sit",
    "tests",
    "defects",
    "impact",
    "trace",
    "github",
    "ci",
    "risks",
    "tasks",
    "copilot",
  ]) {
    await page.goto("/" + area + "?rid=" + missing);
    await expect(
      page.getByRole("alert").filter({ hasText: "無法開啟這筆需求" }),
    ).toBeVisible();
    await expect(
      page.locator(".rc fieldset,.rc form,select[aria-label=Decision]"),
    ).toHaveCount(0);
  }
  await page.getByRole("link", { name: "回需求清單" }).click();
  await expect(page.locator(".briefRow").first()).toBeVisible();
  await page.goto("/tasks?task=" + missing);
  await expect(page.getByRole("alert")).toContainText(/找不到|無法開啟/);
});

test("精簡輸入、舊網址、摘要與細節收合", async ({ page: p }) => {
  await p.goto("/new");
  await expect(p.locator(".extraFields input")).toBeHidden();
  await expect(p.locator(".sourceSwitch")).not.toContainText("Salesforce");
  await p.getByRole("button", { name: "貼上客戶 Email" }).click();
  await p.locator("input[name=customer]").fill("沐禾選品");
  await p.locator("input[name=project]").fill("會員中心");
  await p
    .locator("textarea[name=original]")
    .fill("主旨：訂單顯示退款進度\n希望能看見退款目前進度。");
  await p.getByRole("button", { name: "AI 分析需求" }).click();
  await expect(p.locator("h1")).toHaveText("訂單顯示退款進度");
  await expect(p.locator(".blockitem:visible")).toHaveCount(4);
  await expect(p.locator(".reviewTabs")).toHaveCount(0);
  await expect(p.locator("#criteria")).not.toContainText("Given ");
  await expect(p.getByRole("button", { name: "分析需求變更" })).toHaveCount(0);
  await p.getByRole("button", { name: "查看完整規格", exact: true }).click();
  await expect(p.getByRole("button", { name: "分析需求變更" })).toBeVisible();
  await expect(p.locator("#criteria")).toContainText("Given ");
  await p.goto("/owner/projects");
  await expect(p).toHaveURL(/\/projects$/);
  await p.locator(".projectName").filter({ hasText: "會員中心" }).click();
  await p.locator(".projectMoreTabs summary").click();
  await p.getByRole("tab", { name: "時程", exact: true }).click();
  await expect(p.locator(".projectDetail")).toContainText("尚未安排工作");
  await p.getByRole("tab", { name: "交付證據", exact: true }).click();
  await expect(p.locator(".projectTools")).toContainText("RTM");
  await p.getByRole("tab", { name: "驗收", exact: true }).click();
  await expect(p.locator(".projectTools")).toContainText("UAT");
  await p.goto("/");
  await p.getByRole("button", { name: "AI 助手", exact: true }).click();
  await expect(p.getByLabel("Ask assistant")).toBeInViewport();
  await expect(p.locator(".aiDrawer")).toBeVisible();
  await expect(p.locator(".aiDrawer .copilotActions > *")).toHaveCount(3);
  await expect(p.locator(".aiDrawer .weekPane")).toHaveCount(0);
  await p.keyboard.press("Escape");
  await p.getByRole("button", { name: "產生週報", exact: true }).click();
  await expect(p.locator(".weekPane")).toBeVisible();
  await expect(p.getByLabel("Ask assistant")).toHaveCount(0);
  await expect(p.locator(".aiDrawer .copilotActions")).toHaveCount(0);
});
