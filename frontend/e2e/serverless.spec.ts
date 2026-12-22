import { test, expect } from "@playwright/test";

test("AC-050 背景分析可離開頁面，重新進入後自動顯示分析結果", async ({
  page,
}) => {
  await page.goto("/new");
  await page.getByRole("button", { name: "套用需求範本" }).click();
  await page.locator("dialog .option").first().click();
  await page.getByRole("button", { name: "AI 分析需求", exact: true }).click();
  await expect(page.locator(".review .badge")).toHaveText("待釐清", {
    timeout: 20000,
  });
  const path = page.url();
  await page.goto("/requirements");
  // 控制第一次重新載入的回應，讓執行極快的本機 Mock 也能重現排隊中的畫面。
  await page.route(
    /\/api\/requirements\/[a-f0-9-]+$/,
    async (route) => {
      const response = await route.fetch();
      const doc = await response.json();
      await route.fulfill({
        response,
        json: { ...doc, status: "Analyzing", result: null },
      });
    },
    { times: 1 },
  );
  await page.goto(path);
  await expect(page.getByText(/分析進行中，結果會自動更新/)).toBeVisible();
  await expect(page.locator(".review .badge")).toHaveText("待釐清", {
    timeout: 15000,
  });
  await expect(page.locator("#summary")).toBeVisible();
});
