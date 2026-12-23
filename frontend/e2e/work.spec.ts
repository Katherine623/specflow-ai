import { test, expect, type Page } from "@playwright/test";
import { randomUUID } from "node:crypto";
const button = (p: Page, name: string) =>
  p.getByRole("button", { name, exact: true });
const password = randomUUID();
test("Private workspace with invitation, assignment, updates and logout", async ({
  page: p,
  browser,
}) => {
  test.setTimeout(110000);
  await p.goto("/login");
  await expect(p.locator(".authBox")).toBeVisible();
  await p.screenshot({ path: "../.local/work-login.png" });
  await button(p, "建立工作區").click();
  await p.locator("[name=organization]").fill("產品營運組");
  await p.locator("[name=name]").fill("專案負責人");
  const email = randomUUID() + "@example.org";
  await p.locator("[name=email]").fill(email);
  await p.locator("[name=password]").fill(password);
  await button(p, "建立並進入工作區").click();
  await expect(p.locator(".teamPulse")).toContainText("第一個任務");
  await expect(p.locator("body")).not.toContainText("Demo Company");
  await p.goto("/users");
  await p.getByPlaceholder("姓名").fill("測試工程師");
  const address = randomUUID() + "@example.org";
  await p.getByPlaceholder("Email").fill(address);
  await p.locator("form:has([type=email]) select").selectOption("Engineer");
  await button(p, "新增成員").click();
  const invitation = await p.getByTestId("invite").innerText();
  await p.goto("/new");
  await expect(button(p, "套用需求範本")).toHaveCount(0);
  await p.locator(".extraFields summary").click();
  for (const [k, v] of Object.entries({
    customer: "設計部",
    project: "客戶入口",
    title: "更新退貨表單",
    original: "表單需檢查訂單狀態。",
  }))
    await p.locator("[name=" + k + "]").fill(v);
  await button(p, "儲存草稿").click();
  await p.getByRole("link", { name: "分派與追蹤" }).click();
  await button(p, "新增任務").click();
  await p.locator("[name=taskTitle]").fill("核對退貨訂單的邊界日期");
  await p
    .getByLabel("Task assignee")
    .selectOption({ label: "測試工程師 · Engineer" });
  await p.locator("[name=due]").fill("2025-03-01");
  await button(p, "建立任務").click();
  await expect(p.locator(".workCard")).toContainText("逾期");
  await p.screenshot({ path: "../.local/work-board.png" });
  const w = await browser.newPage({ viewport: { width: 390, height: 844 } });
  await w.goto(new URL("/login", p.url()).href);
  await button(w, "接受邀請").click();
  await w.locator("[name=email]").fill(address);
  await w.locator("[name=code]").fill(invitation);
  await w.locator("[name=password]").fill(randomUUID());
  await button(w, "啟用帳號").click();
  await w.getByRole("link", { name: "任務看板" }).click();
  await expect(w.locator(".workCard")).toContainText("退貨訂單");
  await expect(button(w, "新增任務")).toHaveCount(0);
  await w.locator(".workCard").click();
  await w.getByLabel("Task status").selectOption("blocked");
  await w.locator("[name=comment]").fill("需要退貨截止日清單");
  await button(w, "儲存進度").click();
  await expect(w.locator("[data-stage=blocked] .workCard")).toBeVisible();
  expect(
    await w.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
  ).toBeTruthy();
  await w.close();
  await p.reload();
  await p.locator("[data-stage=blocked] .workCard").click();
  await expect(p.locator(".event").first()).toContainText("需要退貨截止日清單");
  await p.getByLabel("Task status").selectOption("done");
  await button(p, "儲存進度").click();
  await expect(p.locator("[data-stage=done] .workCard")).not.toContainText(
    "逾期",
  );
  await button(p, "Profile").click();
  await button(p, "登出").click();
  await button(p, "登入工作區").click();
  await p.locator("[name=email]").fill(email);
  await p.locator("[name=password]").fill(password);
  await button(p, "登入工作區").click();
  await expect(p.locator(".teamPulse")).toContainText("已完成");
  await p.goto("/meetings");
  await expect(p.getByLabel("Meeting source")).toHaveCount(0);
  await expect(p.locator(".rc form textarea")).toBeVisible();
  await expect(p.locator("body")).not.toContainText("Delegation");
});
