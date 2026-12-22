import { test, expect, type Page } from "@playwright/test";

const button = (p: Page, name: string) =>
  p.getByRole("button", { name, exact: true });
const tab = (p: Page, name: string) =>
  p.getByRole("tab", { name, exact: true });
async function create(p: Page) {
  await p.goto("/new");
  await button(p, "套用需求範本").click();
  await p.locator("dialog .option").first().click();
  await button(p, "AI 分析需求").click();
  await button(p, "套用建議答覆").click();
  await button(p, "依答覆重新分析").click();
  await button(p, "確認").click();
  await expect(p.locator(".review .badge")).toHaveText("待審核");
  await button(p, "Edit summary").click();
  await p.getByLabel("SUM", { exact: true }).fill("交付測試");
  await button(p, "儲存草稿").click();
  await expect(p.locator("#summary")).toContainText("人工修改");
  await button(p, "核准需求").click();
  await button(p, "確認").click();
  await expect(p.locator(".review .badge")).toHaveText("已核准");
  await button(p, "建立 Jira 議題").click();
  await button(p, "確認").click();
  await expect(p.locator(".hint")).toContainText(/工作區工單 #\d+-\d+/);
  return (await p.locator(".hint b").innerText()).trim();
}
async function scenario(p: Page, value: string) {
  await p.getByLabel("Sync scenario").selectOption(value);
  const response = p.waitForResponse(
    (r) => r.url().endsWith("/sync") && r.request().method() === "POST",
  );
  await button(p, "立即同步").click();
  expect((await response).status()).toBe(200);
  await expect(p.getByLabel("Sync scenario")).toHaveValue("");
}
test("AC-021 022 023 024 025 • progress, UAT, webhooks, version tabs and timeline", async ({
  page: p,
}) => {
  const key = await create(p);
  await button(p, "查看完整規格").click();
  await expect(p.getByRole("tab")).toHaveCount(3);
  await tab(p, "需求總覽").click();
  await expect(p.locator(".overview")).toContainText("交付測試");
  await p.locator(".reviewMoreTabs summary").click();
  await tab(p, "歷史版本").click();
  await p.locator("button.option").first().click();
  await expect(p.locator("dialog pre")).toContainText("交付測試");
  await button(p, "Close").click();
  await tab(p, "Jira 交付").click();
  await expect(p.locator(".ticketHead")).toContainText(key);
  await scenario(p, "delayed");
  await expect(p.locator(".ticketHead")).toContainText("逾期 4 天");
  await scenario(p, "blocked");
  await expect(p.locator(".ticketHead")).toContainText("Blocked");
  await scenario(p, "done");
  await expect(p.locator(".ticketHead")).toContainText("Done");
  await expect(p.locator(".uatNotice")).toContainText("待獨立驗證");
  await expect(p.locator(".pageHead .badge")).toHaveText("已建單");
  await scenario(p, "reopened");
  await button(p, "狀態歷史").click();
  await expect(p.locator(".records")).toContainText("Done → Reopened");
  await scenario(p, "duplicate");
  await scenario(p, "out_of_order");
  await button(p, "Webhook 事件").click();
  await expect(p.locator(".records")).toContainText("去重 1");
  await expect(p.locator(".records")).toContainText("忽略舊資料");
  await button(p, "進度對帳").click();
  await button(p, "同步紀錄").click();
  await expect(p.locator(".record").first()).toContainText("資料一致");
  await scenario(p, "rate_limit");
  await expect(p.locator(".deliveryPanel .warn")).toContainText("最早重試時間");
  await p.locator(".reviewMoreTabs summary").click();
  await tab(p, "活動時間軸").click();
  for (const text of [
    "建立需求",
    "AI 分析完成",
    "人工修改",
    "需求核准",
    "Jira 建單成功",
    "Done → Reopened",
  ])
    await expect(p.locator(".timeline")).toContainText(text);
  await p.reload();
  await expect(p.locator(".timeline")).toContainText(key);
});
test("AC-026 027 028 • list filters, direct sync, drawer, error recovery, columns and tablet", async ({
  page: p,
}) => {
  const key = await create(p);
  await p.goto("/requirements");
  await expect(p.locator(".briefGrid")).toContainText("下一步");
  await button(p, "交付詳情").click();
  await p.getByRole("searchbox").fill(key);
  await expect(p.locator("tbody tr")).toHaveCount(1);
  await button(p, "Sync " + key).click();
  await expect(p.getByRole("alert")).toContainText(key);
  await button(p, "Columns").click();
  await p.getByLabel("逾期天數").check();
  await button(p, "完成").click();
  await p.reload();
  await button(p, "重新整理清單").click();
  await expect(p.locator("thead")).toContainText("逾期天數");
  await p.getByRole("searchbox").fill(key);
  await expect(p.locator("tbody tr")).toHaveCount(1);
  await p.locator('.gridTools button[aria-label^="Details"]').first().click();
  await scenario(p, "delayed");
  await button(p, "Close").click();
  await button(p, "已逾期").click();
  await expect(p.locator("td[data-col=overdue_days]")).toHaveText("4");
  await p.locator('.gridTools button[aria-label^="Details"]').first().click();
  await scenario(p, "failure");
  await expect(p.locator("dialog .warn")).toContainText("保留最後有效資料");
  await button(p, "Close").click();
  await button(p, "同步異常").click();
  await expect(p.locator("tbody")).toContainText("同步失敗");
  await button(p, "Sync " + key).click();
  await expect(p.locator(".tablebox .empty")).toBeVisible();
  await button(p, "開發中").click();
  await expect(p.locator("tbody")).toContainText(key);
  await p.setViewportSize({ width: 820, height: 1000 });
  await button(p, "Language").click();
  await p.locator('.gridTools button[aria-label^="Details"]').first().click();
  await expect(p.locator("dialog")).toContainText("Jira delivery");
  expect(
    await p.locator("dialog").evaluate((x) => x.scrollWidth <= x.clientWidth),
  ).toBeTruthy();
  await button(p, "Close").click();
  const translatedKey = key.replace("工作區工單", "Local issue");
  await p.getByText(translatedKey, { exact: true }).first().click();
  await expect(p.locator(".ticketHead")).toContainText(translatedKey);
  await expect(tab(p, "Jira delivery")).toHaveAttribute(
    "aria-selected",
    "true",
  );
});
test("AC-029 • viewer sees delivery without sync controls and cross-tenant access is rejected", async ({
  page: p,
}) => {
  const key = await create(p);
  const url = p.url().split("?")[0] + "?tab=delivery";
  await button(p, "Profile").click();
  await p.locator(".switchWorkspace summary").click();
  await p
    .locator("dialog .option")
    .filter({ hasText: "Northline Systems" })
    .filter({ hasText: "Viewer" })
    .click();
  await expect(p.locator(".profile")).toContainText("Viewer");
  await p.goto(url);
  await expect(p.locator(".ticketHead")).toContainText(key);
  await expect(button(p, "立即同步")).toHaveCount(0);
  await button(p, "Profile").click();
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
