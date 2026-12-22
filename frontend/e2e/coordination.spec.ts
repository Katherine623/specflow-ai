import { expect, test } from "@playwright/test";

test("跨專案交期、決策與週報", async ({ page }) => {
  await page.goto("/");
  await expect(page.locator(".profile")).toBeVisible();
  const headers = {
    Authorization:
      "Bearer " + (await page.evaluate(() => sessionStorage.token)),
  };
  async function post(path: string, data: object) {
    const res = await page.request.post("/api/" + path, { headers, data });
    expect(res.status(), await res.text()).toBe(200);
    return res.json();
  }
  const me = await (await page.request.get("/api/me", { headers })).json();
  const today = (
    await (await page.request.get("/api/tasks", { headers })).json()
  ).today;
  const key = Date.now();
  const first = "入口網站 " + key;
  for (const name of [first, "驗證服務 " + key]) {
    const plan = await post("plans", {
      name,
      status: "active",
      owner_id: me.id,
    });
    await post("tasks", {
      title: "驗收 " + name,
      assignee_id: me.id,
      project_id: plan.id,
      due: today,
    });
  }
  await page.goto("/projects");
  const overlaps = page.locator(".coord .overlaps");
  await overlaps.locator("summary").click();
  await expect(
    overlaps.getByRole("link", { name: "驗收 " + first }),
  ).toHaveAttribute("href", /tasks\?task=/);
  await overlaps.getByRole("link", { name: first + " · 風險與決策" }).click();
  const desk = page.locator(".decisionDesk");
  await desk.getByRole("button", { name: "提出決策" }).click();
  const dialog = page.getByRole("dialog");
  const question = "應先驗收哪項服務？";
  await dialog.getByLabel("需要決定什麼").fill(question);
  await dialog.getByLabel("方案 1").fill("先驗收入口");
  await dialog.getByLabel("方案 2").fill("先驗收入口");
  await dialog.getByLabel("逾期影響").fill("錯過測試時段");
  await dialog.getByRole("button", { name: "送出提案" }).click();
  await expect(dialog.getByRole("alert")).toContainText("不同方案");
  await dialog.getByLabel("方案 2").fill("先驗收登入");
  await dialog.getByRole("button", { name: "送出提案" }).click();
  await expect(desk.locator(".pending")).toContainText(question);
  await page.goto("/");
  await expect(page.locator(".focusCounts")).toBeVisible();
  await expect(page.locator(".coord")).toHaveCount(0);
  await page.goto("/projects");
  await page.locator(".coord .requests summary").click();
  const pending = page
    .locator(".coord .requests a")
    .filter({ hasText: question });
  await expect(pending).toBeVisible();
  for (const width of [390, 768, 1440]) {
    await page.setViewportSize({ width, height: 900 });
    await expect(pending).toBeVisible();
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth),
    ).toBeLessThanOrEqual(width + 1);
  }
  await page.setViewportSize({ width: 390, height: 840 });
  await pending.click();
  await desk.getByRole("button", { name: "選擇方案" }).click();
  await dialog.getByRole("radio", { name: "先驗收登入" }).check();
  await dialog.getByLabel("決策理由").fill("入口依賴登入服務");
  await dialog.getByRole("button", { name: "確認決策" }).click();
  await desk.locator("summary").first().click();
  await expect(desk).toContainText("入口依賴登入服務");
  const report = await (
    await page.request.get("/api/briefing/weekly", {
      headers,
      params: { project: first },
    })
  ).json();
  expect(report.en).toContain("先驗收登入");
  expect(report.zh).toContain("入口依賴登入服務");
  await page.goto("/");
  await expect(page.locator(".dayHead")).toBeVisible();
  await expect(pending).toHaveCount(0);
  for (const title of ["入口權限", "驗收名單"]) {
    const res = await page.request.post("/api/requirements", {
      headers,
      data: {
        title,
        customer: "澄光零售",
        project: first,
        source: "Email",
        original: "主管希望確認部門的驗收範圍",
      },
    });
    expect(res.status()).toBe(201);
  }
  await page.goto(
    "/projects?project=" + encodeURIComponent(first) + "&view=readiness",
  );
  const batch = page.locator(".batch");
  await batch.locator("summary").click();
  await batch.getByLabel(/入口權限/).check();
  await batch.getByRole("button").click();
  await expect(batch.getByRole("status")).toContainText("未納入的需求 1");
  await expect(batch.getByRole("status")).toContainText("共用工作 1");
  await batch.getByLabel(/驗收名單/).check();
  await expect(batch.getByRole("status")).toHaveCount(0);
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(391);
});
