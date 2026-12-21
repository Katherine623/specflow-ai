import { test, expect } from "@playwright/test";
import { schedule } from "./delivery";
test("交期與發布準備 · 桌機、平板、手機與英語深色模式", async ({ page: p }) => {
  await p.goto("/");
  await expect(p.locator(".profile")).toBeVisible();
  const url = await schedule(p, "區域報表權限升級");
  await expect(p.locator(".toast")).toHaveCount(0);
  for (const [width, height] of [
    [1440, 960],
    [768, 1024],
    [390, 844],
  ]) {
    await p.setViewportSize({ width, height });
    await expect(p.locator(".delayImpact .step")).toHaveCount(4);
    await expect
      .poll(() => p.evaluate(() => document.documentElement.scrollWidth))
      .toBeLessThanOrEqual(width);
    await p.evaluate(() => document.fonts.ready.then(() => true));
    if (process.env.SF_CAPTURE)
      await p.screenshot({
        path: "../docs/screenshots/delivery/impact-" + width + ".png",
        fullPage: true,
      });
  }
  await p.setViewportSize({ width: 1440, height: 960 });
  await p.getByRole("button", { name: "收合詳細資訊" }).click();
  await expect(p.locator(".delayImpact .step")).toHaveCount(0);
  if (process.env.SF_CAPTURE)
    await p.screenshot({
      path: "../docs/screenshots/delivery/overview.png",
      fullPage: true,
    });
  await p.setViewportSize({ width: 390, height: 844 });
  await p.getByRole("tab", { name: "發布準備" }).click();
  await expect(p.locator(".readinessSummary.blocked")).toContainText(
    "目前不可發布",
  );
  await expect(
    p.locator(".readinessItem").first().getByRole("link"),
  ).toHaveAttribute("href", /tasks\?task=/);
  await p.setViewportSize({ width: 1440, height: 960 });
  if (process.env.SF_CAPTURE)
    await p.screenshot({
      path: "../docs/screenshots/delivery/blocked.png",
      fullPage: true,
    });
  await p.evaluate(() => {
    localStorage.lang = "en";
    localStorage.theme = "dark";
  });
  await p.goto(url);
  await expect(p.locator(".delayImpact")).toContainText("May slip by 3 days");
  await expect(p.locator(".delayImpact")).toContainText(
    "Task overdue by 1 day · Blocked",
  );
  await expect(p.locator("html")).toHaveClass(/dark/);
  if (process.env.SF_CAPTURE)
    await p.screenshot({
      path: "../docs/screenshots/delivery/dark.png",
      fullPage: true,
    });
});
