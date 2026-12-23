import { test, expect } from "@playwright/test";
import { readFileSync } from "node:fs";
const snapshot = JSON.parse(
  readFileSync("../backend/app/presentation.json", "utf8"),
);

for (const [width, entry, email] of [
  [1440, "/owner/requirements", false],
  [390, "/owner/requirements", false],
  [1440, "/login", true],
  [390, "/login?owner=1", true],
] as const) {
  test("私人登入、展示隔離與結束鎖定 " + entry + " " + width, async ({ page }) => {
    await page.setViewportSize({ width, height: 850 });
    let signedIn = false;
    const extra: string[] = [];
    await page.route("**/api/**", (route) => {
      const req = route.request();
      const path = new URL(req.url()).pathname;
      if (path === "/api/access")
        return route.fulfill({
          json: signedIn
            ? { owner: true, expires_in: 3600, auto_demo: true, signup: false }
            : { owner_locked: true, ...(email ? { owner_login: "email" } : {}) },
        });
      if (path === "/api/owner/unlock" && req.method() === "POST") {
        expect(req.headers()["x-specflow-owner"]).toBeUndefined();
        const login = req.postDataJSON();
        signedIn =
          login.username === (email ? "private@example.test" : "owner") &&
          login.password === "sample-only";
        return route.fulfill({ status: signedIn ? 200 : 403, json: {} });
      }
      if (
        path === "/api/owner/present" &&
        signedIn &&
        req.method() === "POST"
      ) {
        signedIn = false;
        return route.fulfill({ json: snapshot });
      }
      if (path === "/api/owner/lock") {
        signedIn = false;
        return route.fulfill({ json: {} });
      }
      if (signedIn) {
        const account = {
          id: "test",
          name: "Alex Chen",
          role: "PM",
          slug: "a",
          demo: true,
          org: "Northline Systems",
        };
        if (path === "/api/accounts") return route.fulfill({ json: [account] });
        if (path === "/api/demo-login")
          return route.fulfill({ json: { token: "local-only" } });
        if (path === "/api/me") return route.fulfill({ json: account });
        if (path === "/api/briefing")
          return route.fulfill({
            json: {
              today: snapshot.date,
              items: [],
              projects: [],
              completed: 0,
            },
          });
        if (path === "/api/logout")
          return route.fulfill({ json: { ok: true } });
        if (path === "/api/hub")
          return route.fulfill({ json: { systems: [], events: [] } });
      }
      extra.push(path);
      return route.fulfill({
        status: 401,
        json: { detail: "Owner login required" },
      });
    });
    await page.goto(entry);
    const login = page.getByRole("button", { name: "登入", exact: true });
    const pw = page.locator('input[type="password"]');
    await expect(login).toBeVisible();
    await expect(page.getByText("Demo Login")).toHaveCount(0);
    if (email) {
      const address = page.getByLabel("電子信箱", { exact: true });
      await expect(address).toHaveValue("");
      await expect(address).toHaveAttribute("type", "email");
      await page.getByText("忘記密碼？").click();
      await expect(page.locator(".recovery p")).toBeVisible();
      await page.getByText("忘記密碼？").click();
      await address.fill("other@example.test");
      await pw.fill("sample-only");
      await login.click();
      await expect(page.getByRole("alert")).toContainText("登入失敗");
      await expect(pw).toHaveValue("");
      await address.fill("private@example.test");
      expect(page.url()).not.toContain("@");
    }
    await pw.fill("bad");
    await login.click();
    await expect(page.getByRole("alert")).toContainText("登入失敗");
    await expect(pw).toHaveValue("");
    await pw.fill("sample-only");
    await login.click();
    await expect(page.locator(".dayHead")).toBeVisible();
    await page.locator(".profile").click();
    await page.getByText("私人展示選單").click();
    await page.getByRole("button", { name: /開始展示/ }).click();
    await expect(page.locator(".pRow")).toHaveCount(3);
    expect(signedIn).toBe(false);
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    ).toBe(true);
    await page.locator(".pCounts .late").click();
    await expect(page.locator(".pRow")).toHaveCount(1);
    await page.locator(".pRow").click();
    await page.getByText("查看變更影響").click();
    await expect(page.locator(".insight")).toContainText("七天");
    await page.keyboard.press("Escape");
    await page.getByText("專案追蹤", { exact: true }).click();
    await page.getByRole("searchbox").fill("SPEC-202");
    await page.locator(".pRow").click();
    await expect(page.locator("dialog")).toContainText("仍需使用者驗收");
    await page.keyboard.press("Escape");
    await page.getByText("查看週報").click();
    await page.getByText("English", { exact: true }).click();
    await expect(page.locator("dialog pre")).toContainText("Weekly progress");
    await page.keyboard.press("Escape");
    await page.getByRole("button", { name: "Language" }).click();
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    ).toBe(true);
    await page.getByRole("button", { name: "End presentation" }).click();
    await expect(
      page.getByRole("button", { name: "Sign in", exact: true }),
    ).toBeVisible();
    expect(extra).toEqual([]);
  });
}
