import { expect, test, type Page } from "@playwright/test";

const banned =
  /Demo|Mock|Sample|Simulat|Fake|Practice|Fictional|Dummy|模擬|虛構|練習|示範|範例/i;
// 在另一個組織操作，避免影響其他測試使用的工作區資料。
async function useAccount(p: Page, org: string, role: string) {
  await p.goto("/");
  await p.getByRole("button", { name: "Profile" }).click();
  await p.locator(".switchWorkspace summary").click();
  await p
    .locator("dialog .option")
    .filter({ hasText: org })
    .filter({ hasText: role })
    .click();
  await expect(p.locator(".org")).toContainText(org);
  await expect(p.locator(".profile")).toContainText(role);
}

test("整合中心依序顯示四個系統，同步後可從動態建立需求，首頁顯示最新外部動態", async ({
  page: p,
}) => {
  await useAccount(p, "Ternion Digital", "PM");
  await p.getByRole("button", { name: "Profile" }).click();
  await p
    .locator("dialog .accountNav")
    .getByRole("link", { name: "整合中心" })
    .click();
  const cards = p.locator(".hubCard");
  await expect(cards.locator("h2")).toHaveText([
    "Salesforce",
    "Confluence",
    "Jira",
    "GitHub",
  ]);
  await expect(p.locator("main")).not.toContainText(banned);
  await expect(p.locator(".hubReset")).toHaveCount(0);
  // 第一次開啟就已自動同步，最新動態不是空白。
  await expect(p.locator(".hubEvents li").first()).toBeVisible();
  const salesforce = cards.filter({ hasText: "Salesforce" });
  await expect(salesforce).toContainText("已連線");
  const synced = p.waitForResponse(
    (r) =>
      r.url().endsWith("/api/hub/salesforce/sync") &&
      r.request().method() === "POST",
  );
  await salesforce.getByRole("button", { name: /立即同步/ }).click();
  expect((await synced).status()).toBe(200);
  await expect(p.getByRole("alert")).toContainText("已同步 Salesforce");
  const event = p
    .locator(".hubEvents li")
    .filter({ has: p.locator(".hubSystem", { hasText: "Salesforce" }) })
    .first();
  await expect(event).toBeVisible();
  await expect(p.locator("main")).not.toContainText(banned);
  await event.getByRole("button", { name: "轉成需求" }).click();
  await expect(p).toHaveURL(/\/requirements\/[0-9a-f-]{36}/);
  await expect(p.locator(".review h1")).toBeVisible();

  await p.goto("/");
  const digest = p.locator(".hubDigest");
  await expect(digest).toContainText("外部動態");
  expect(await digest.locator(".hubDigestItem").count()).toBeLessThanOrEqual(3);
  await expect(digest.locator(".hubDigestItem").first()).toBeVisible();
  await digest.getByRole("link", { name: /整合中心/ }).click();
  await expect(p.locator("main h1")).toHaveText("整合中心");

  await useAccount(p, "Ternion Digital", "Viewer");
  await p.goto("/integrations");
  await expect(cards).toHaveCount(4);
  await expect(p.locator(".hubSync")).toHaveCount(0);
  await expect(p.locator("button.hubAction")).toHaveCount(0);
  await expect(p.locator(".hubReset")).toHaveCount(0);

  // 管理員可重設整合資料，四個系統重新同步一次，故事從第一步開始。
  await useAccount(p, "Ternion Digital", "Admin");
  await p.goto("/integrations");
  await expect(p.locator(".hubEvents li").first()).toBeVisible();
  await p.getByRole("button", { name: "重設整合資料" }).click();
  const dialog = p.getByRole("dialog");
  await expect(dialog).toContainText("故事從頭開始");
  const reset = p.waitForResponse(
    (r) =>
      r.url().endsWith("/api/hub/reset") && r.request().method() === "POST",
  );
  await dialog.getByRole("button", { name: "確認重設" }).click();
  expect((await reset).status()).toBe(200);
  await expect(p.getByRole("alert")).toContainText("已重設整合資料");
  await expect(dialog).toHaveCount(0);
  await expect(
    p.locator(".hubEvents li").filter({ hasText: "新客訴案件" }),
  ).toHaveCount(1);
  for (const synced of await cards.locator("dd").all())
    await expect(synced).not.toHaveText("尚未同步");
  await expect(p.locator("main")).not.toContainText(banned);
});
