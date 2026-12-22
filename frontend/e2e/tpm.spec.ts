import { test, expect } from "@playwright/test";
test("跨國企業報表權限 · 提案、重審、相依性、逐條驗收及週報", async ({
  page: p,
}) => {
  const button = (name: string) => p.getByRole("button", { name, exact: true });
  await p.goto("/");
  await p.locator(".profile").click();
  await p.getByRole("link", { name: "管理工作區資料" }).click();
  await button("開啟報表權限案例").click();
  await expect(p.locator(".review .badge")).toHaveText("待釐清");
  await button("產生客戶追問").click();
  await expect(p.getByLabel("Follow-up draft")).toHaveValue(/Hello/);
  await p.keyboard.press("Escape");
  await button("查看完整規格").click();
  await button("分析需求變更").click();
  await button("帶入七天代理情境").click();
  await button("比較影響").click();
  await expect(p.locator(".changePane")).toContainText("跨部門");
  await p.locator(".changePane textarea").last().fill("先驗證存取安全");
  await p.locator(".changePane input[type=checkbox]").check();
  await button("保存並建立新版本").click();
  await expect(p.locator(".review .badge")).toHaveText("草稿");
  await button("AI 分析").click();
  await expect(p.locator(".review .badge")).toHaveText("待審核");
  await button("核准需求").click();
  await p.locator("dialog .primary").click();
  await expect(p.locator(".review .badge")).toHaveText("已核准");
  await button("建立 Jira 議題").click();
  await p.locator("dialog .primary").click();
  await expect(p.locator(".review .badge")).toHaveText("已建單");
  await p.goto("/projects");
  await button("時程表").click();
  await expect(p.locator(".schedule")).toContainText("部門主管驗收");
  await button("清單").click();
  await p
    .locator(".projectName")
    .filter({ hasText: "跨國企業報表權限管理" })
    .first()
    .click();
  await expect(p.getByRole("tab")).toHaveCount(5);
  await expect(p.locator(".projectStats")).toContainText("相依性");
  await expect(p.locator(".projectStats")).toContainText("有前置工作未完成");
  await p.getByRole("tab", { name: "工作", exact: true }).click();
  await expect(p.locator(".projectDetail")).toContainText("等待前置工作");
  await p.getByRole("button", { name: /前置工作/ }).first().click();
  await button("儲存相依性").click();
  await expect(p.getByRole("button", { name: "儲存相依性", exact: true })).toHaveCount(0);
  await button("標記完成").and(p.locator(":enabled")).first().click();
  await expect(p.locator(".projectDetail")).not.toContainText("等待前置工作");
  await button("標記完成").click();
  await p.locator(".projectMoreTabs summary").click();
  await p.getByRole("tab", { name: "交付證據", exact: true }).click();
  await expect(p.locator(".projectDetail")).toContainText("交付證據");
  if (await button("模擬開發完成").count()) {
    await button("模擬開發完成").click();
    await expect(p.locator(".projectDetail")).toContainText(/更新於|Done|完成/);
  }
  await p.locator(".projectMoreTabs summary").click();
  await p.getByRole("tab", { name: "發布準備", exact: true }).click();
  await expect(p.locator(".readinessSummary")).toContainText(/目前不可發布|等待確認|可以發布/);
  await expect(
    p.locator(".readinessList .readinessItem").filter({ hasText: "待處理" }).first(),
  ).toContainText(/查看程式變更|檢查需求|查看建置結果|查看測試案例|查看整合測試|查看驗收紀錄|查看缺陷|核對交付證據|查看開發進度/);
  await expect(
    p
      .locator(".readinessList .readinessItem")
      .filter({ hasText: "待處理" })
      .first()
      .getByRole("link"),
  ).toHaveAttribute("href", /\/(github|ci|tests|trace|uat|sit|defects)\?rid=|\/requirements\//);
  await p.getByRole("tab", { name: "驗收", exact: true }).click();
  await p.locator(".acList>summary").first().click();
  await p.locator(".acList details summary").first().click();
  await p.getByLabel("Acceptance result").first().selectOption("failed");
  await p.getByPlaceholder("退回原因").first().fill("跨部門資料未隔離");
  await button("儲存驗收結果").click();
  await expect(p.locator(".acList")).toContainText("跨部門資料未隔離");
  await button("AI 助手").click();
  await button("產生中英文週報").click();
  await expect(p.locator(".weekPane pre")).toContainText("下週優先行動");
  await button("編輯草稿").click();
  await expect(p.getByLabel("中文草稿")).toBeVisible();
});
test("手機可建立持久化專案及里程碑", async ({ page: p }) => {
  await p.setViewportSize({ width: 390, height: 844 });
  await p.goto("/projects");
  await p.getByRole("button", { name: "建立專案" }).click();
  await p.locator("dialog input").first().fill("亞太地區升級");
  await p.getByRole("checkbox", { name: "Rollback 方案已確認" }).check();
  await p.getByRole("button", { name: /里程碑/ }).click();
  await p.getByLabel("Milestone", { exact: true }).fill("驗收會議");
  await p.getByLabel("Target date").fill("2027-02-01");
  await p.getByRole("button", { name: "儲存計畫" }).click();
  await expect(
    p.locator(".projectName").filter({ hasText: "亞太地區升級" }),
  ).toBeVisible();
  await p.reload();
  await p.getByRole("button", { name: "時程表" }).click();
  await expect(p.locator(".schedule")).toContainText("驗收會議");
  expect(
    await p.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(390);
});
