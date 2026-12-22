import { test, expect } from "@playwright/test";

test("手機從私人會議轉到任務，再回會議核對完成狀態", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  await expect(page.locator(".profile")).toBeVisible();
  const headers = {
    Authorization:
      "Bearer " + (await page.evaluate(() => sessionStorage.token)),
  };
  const me = await (await page.request.get("/api/me", { headers })).json();
  const project = "轉交驗收 " + Date.now();
  const plan = await (
    await page.request.post("/api/plans", {
      headers,
      data: { name: project, status: "active", owner_id: me.id },
    })
  ).json();
  const name = "核對外部帳號";
  const res = await page.request.post("/api/meetings", {
    headers,
    data: {
      mode: "Manual",
      title: "權限會議",
      project,
      notes:
        "決議：私人備忘，不帶入團隊。\n待辦：" +
        name +
        "。負責人：" +
        me.name +
        "，期限：2027-01-03\n待辦：追蹤同一事項。",
    },
  });
  expect(res.ok()).toBe(true);
  const url = "/meetings?project=" + encodeURIComponent(project);
  await page.goto(url);
  const first = page.locator(".meetingRow").first();
  const btn = (text: string) =>
    page.getByRole("button", { name: text, exact: true });
  await first.getByRole("button", { name: "追蹤任務" }).click();
  const form = page.getByRole("dialog");
  await expect(form.getByLabel("任務名稱")).toHaveValue(name);
  await expect(form.getByLabel("負責人")).toHaveValue(me.id);
  await expect(form.getByLabel("截止日")).toHaveValue("2027-01-03");
  await expect(form.getByLabel("專案")).toHaveValue(plan.id);
  await expect(form.getByLabel("專案")).toBeDisabled();
  expect(await form.evaluate((x) => x.scrollWidth <= x.clientWidth + 1)).toBe(
    true,
  );
  await btn("取消").click();
  await first.getByRole("button", { name: "追蹤任務" }).click();
  await btn("確認建立團隊任務").click();
  const link = first.getByRole("link");
  await expect(link).toContainText(name);
  const taskId = (await link.getAttribute("href"))!.split("task=")[1];
  await link.click();
  await expect(page.locator("input[name=taskTitle]")).toHaveValue(name);
  await expect(page.locator(".taskForm")).toContainText(project);
  await expect(page.locator(".taskForm")).not.toContainText("私人備忘");
  await page.getByLabel("Task status").selectOption("done");
  await btn("儲存進度").click();
  await expect(page.locator(".taskForm")).toHaveCount(0);
  await page.goto(url);
  await expect(first.getByRole("link")).toContainText("已完成");
  await btn("追蹤任務").click();
  await btn("連到既有任務").click();
  await form.getByLabel("選擇任務").selectOption(taskId);
  await btn("確認連結").click();
  await expect(page.locator(".meetingRow a")).toHaveCount(2);
  expect(
    (
      await (await page.request.get("/api/tasks", { headers })).json()
    ).tasks.filter((x: { project_id: string }) => x.project_id === plan.id),
  ).toHaveLength(1);
});

test("工作助手與總覽都能直接開啟待決策，改問另一題不保留舊答案", async ({
  page,
}) => {
  await page.goto("/");
  await expect(page.locator(".profile")).toBeVisible();
  const headers = {
    Authorization:
      "Bearer " + (await page.evaluate(() => sessionStorage.token)),
  };
  const me = await (await page.request.get("/api/me", { headers })).json();
  const project = "支援決策 " + Date.now();
  const plan = await (
    await page.request.post("/api/plans", {
      headers,
      data: { name: project, status: "active", owner_id: me.id },
    })
  ).json();
  const question = "是否暫緩第二階段？";
  const item = await (
    await page.request.post("/api/project-decisions", {
      headers,
      data: {
        project_id: plan.id,
        owner_id: me.id,
        due: "2010-03-01",
        question,
        impact: "驗收日變動",
        options: ["暫緩", "照常"],
      },
    })
  ).json();
  await page.reload();
  await expect(page.locator(".digest")).toContainText(question);
  await page.locator(".queueMine").click();
  await expect(
    page.getByRole("link", { name: "只看指派給我的未完成任務" }),
  ).toHaveAttribute("href", "/tasks?view=mine");
  await page.getByRole("button", { name: "AI 助手", exact: true }).click();
  const ask = page.getByLabel("Ask assistant");
  await ask.fill("我的待決策");
  await ask.press("Enter");
  const source = page.locator(".aiDrawer section[aria-live] a").first();
  await expect(source).toContainText(question);
  await ask.fill("另一個問題");
  await expect(source).toHaveCount(0);
  await page.getByRole("button", { name: "今日工作建議" }).click();
  const action = page.locator(".insights a").first();
  await expect(action).toContainText(question);
  await action.click();
  await expect(page).toHaveURL(new RegExp("decision=" + item.id));
  await expect(page.locator(".decisionDesk")).toContainText(question);
});
