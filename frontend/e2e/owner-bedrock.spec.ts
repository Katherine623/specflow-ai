import { test, expect, type Page } from "@playwright/test";

async function useBedrockProfile(page: Page) {
  const flags = { ai: "Bedrock", owner_bedrock: true };
  await page.route("**/api/demo-login", async (route) => {
    const response = await route.fetch();
    const session = await response.json();
    expect(session.profile.id).toBe(route.request().postDataJSON().id);
    await route.fulfill({
      response,
      json: { ...session, profile: { ...session.profile, ...flags } },
    });
  });
  await page.route("**/api/me", async (route) => {
    const response = await route.fetch();
    await route.fulfill({
      response,
      json: { ...(await response.json()), ...flags },
    });
  });
}

test("私人站送出分析前須確認，取消或只存草稿都不送出", async ({ page }) => {
  await useBedrockProfile(page);
  let submissions = 0;
  let creates = 0;
  page.on("request", (r) => {
    if (r.method() === "POST" && r.url().endsWith("/api/requirements"))
      creates++;
  });
  await page.route("**/analyze", async (route) => {
    const body = route.request().postDataJSON();
    expect(body.confirm_bedrock).toBe(true);
    submissions++;
    // 僅在隔離測試讓本機規則處理，絕不呼叫雲端推論。
    delete body.confirm_bedrock;
    await route.continue({ postData: JSON.stringify(body) });
  });
  await page.goto("/new");
  await page.getByRole("button", { name: "套用需求範本" }).click();
  await page.locator("dialog .option").first().click();
  await expect(page.locator(".formNote")).toContainText("Amazon Bedrock");
  page.once("dialog", async (dialog) => {
    expect(dialog.message()).toContain("按用量計費");
    await dialog.dismiss();
  });
  await page.getByRole("button", { name: "AI 分析需求" }).click();
  expect(creates).toBe(0);
  await page.getByRole("button", { name: "儲存草稿" }).click();
  await expect(page.locator(".review .badge")).toHaveText("草稿");
  expect(submissions).toBe(0);
  page.once("dialog", (dialog) => dialog.accept());
  await page.getByRole("button", { name: "AI 分析", exact: true }).click();
  await expect(page.locator(".review .badge")).toHaveText("待釐清", {
    timeout: 20000,
  });
  expect(submissions).toBe(1);
  await page.getByRole("button", { name: "重新分析", exact: true }).click();
  await expect(page.locator("dialog")).toContainText("無每日次數上限");
  await page.getByRole("button", { name: "取消" }).click();
  expect(submissions).toBe(1);
});

test("助手與週報逐次預覽、取消及確認，草稿不自動覆寫", async ({ page }) => {
  await useBedrockProfile(page);
  const submitted: string[] = [];
  await page.route("**/api/advice/**", async (route) => {
    const r = route.request();
    const part = r.url().split("/advice/")[1];
    if (part === "preview") {
      const body = r.postDataJSON();
      await route.fulfill({
        json: {
          id: body.kind,
          context: { project: "雲端入口", question: body.question },
        },
      });
    } else if (part.endsWith("/confirm")) {
      expect(r.postDataJSON()).toEqual({ confirm_bedrock: true });
      submitted.push(part.split("/")[0]);
      await route.fulfill({ status: 202, json: { state: "queued" } });
    } else {
      await route.fulfill({
        json: {
          state: "done",
          result:
            part === "weekly"
              ? { zh: "專案繁中草稿", en: "English project draft" }
              : { text: "先確認驗收日期" },
        },
      });
    }
  });
  await page.goto("/");
  await page.getByRole("button", { name: "AI 助手", exact: true }).click();
  const drawer = page.locator("dialog.aiDrawer");
  await drawer.getByLabel("Ask assistant").fill("今天先處理什麼？");
  const ask = drawer.getByRole("button", { name: "詢問 Bedrock" });
  await ask.click();
  await expect(drawer.locator(".modelReview")).toContainText("雲端入口");
  await drawer.getByRole("button", { name: "取消", exact: true }).click();
  expect(submitted).toEqual([]);
  await ask.click();
  await drawer.getByRole("button", { name: "確認送出這一次" }).click();
  await expect(drawer).toContainText("先確認驗收日期");
  await drawer.getByLabel("Ask assistant").fill("另外一個問題");
  await expect(drawer).not.toContainText("先確認驗收日期");
  await drawer.getByRole("button", { name: "Close", exact: true }).click();
  await page.getByRole("button", { name: "產生週報", exact: true }).click();
  await drawer
    .getByRole("button", { name: "用 Bedrock 撰寫中英文週報" })
    .click();
  await drawer.getByRole("button", { name: "確認送出這一次" }).click();
  await drawer.getByRole("button", { name: "採用中英文草稿" }).click();
  await expect(drawer.getByLabel("中文草稿")).toHaveValue("專案繁中草稿");
  await drawer.getByRole("button", { name: "English", exact: true }).click();
  await expect(drawer.getByLabel("English draft")).toHaveValue(
    "English project draft",
  );
  expect(submitted).toEqual(["assistant", "weekly"]);
});
