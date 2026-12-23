import { expect, type Page } from "@playwright/test";

export async function schedule(p: Page, name?: string, rid?: string) {
  const headers = {
    Authorization: "Bearer " + (await p.evaluate(() => sessionStorage.token)),
  };
  const get = async (route: string) => {
    const response = await p.request.get("/api/" + route, { headers });
    expect(response.ok()).toBeTruthy();
    return response.json();
  };
  const save = async (route: string, data: object, method = "POST") => {
    const response = await p.request.fetch("/api/" + route, {
      method,
      headers,
      data,
    });
    expect(response.status(), await response.text()).toBe(200);
    return response.json();
  };
  const { members, today } = await get("tasks");
  const offset = (days: number) =>
    new Date(Date.parse(today) + days * 86400000).toISOString().slice(0, 10);
  const owner = members.find((x: { role: string }) => x.role === "PM");
  const engineer =
    members.find((x: { role: string }) => x.role === "Engineer") || owner;
  if (!rid) {
    const created = await p.request.post("/api/requirements", {
      headers,
      data: {
        title: "代理主管限時下載報表",
        project: name,
        customer: "澄光零售",
        source: "Email",
        original:
          "區域主管請假時，希望代理人只可下載同部門報表，七天後自動失效。",
      },
    });
    expect(created.status()).toBe(201);
    let doc = await created.json();
    rid = doc.id;
    for (const step of [
      "analyze",
      "analyze",
      "decision?approve=true",
      "jira",
    ]) {
      doc = await save("requirements/" + rid + "/" + step, {
        revision: doc.revision,
        answers: { "Q-1": "只限同部門且在授權期限內的代理人" },
        confirm: true,
      });
    }
    expect(doc.issue.key).toMatch(/^[A-Z][A-Z0-9_]*-\d+(-\d+)?$/);
  }
  const row = rid ? (await get("trace?rid=" + rid)).rows[0] : null;
  const project = row?.project || name;
  const plan = await save("plans", {
    name: project,
    project_id: row?.project_id || null,
    owner_id: owner.id,
    start: offset(-10),
    due: offset(4),
    status: "active",
  });
  const make = async (title: string, due: number, days: number | null) =>
    save("tasks", {
      project_id: plan.id,
      requirement_id: rid || null,
      assignee_id: days ? owner.id : engineer.id,
      title,
      due: offset(due),
      remaining_days: days,
    });
  const api = await make("後端權限 API", -1, null);
  const ui = await make("前端整合", 1, 2);
  const qa = await make("跨部門權限測試", 3, 2);
  const uat = await make("營運主管驗收", 4, 1);
  await save(
    "tasks/" + api.id,
    {
      revision: api.revision,
      status: "blocked",
      comment: "等待資安團隊確認代理主管的存取範圍。",
    },
    "PATCH",
  );
  for (const [end, start] of [
    [ui, api],
    [qa, ui],
    [uat, qa],
  ]) {
    await save(
      "tasks/" + end.id + "/dependencies",
      { revision: end.revision, requires: [start.id] },
      "PUT",
    );
  }
  const url = "/projects?project=" + encodeURIComponent(project);
  await p.goto(url);
  const card = p.locator(".delayImpact");
  await expect(card).toContainText("待確認交期");
  await card.getByRole("button", { name: "更新預計完成日" }).click();
  await p.getByLabel("預計完成日", { exact: true }).fill(offset(2));
  await p.getByRole("button", { name: "儲存預估" }).click();
  await expect(card).toContainText("可能延遲 3 天");
  await expect(card).toContainText("工作已逾期 1 天");
  await card.getByRole("button", { name: "查看受影響工作" }).click();
  await expect(card.locator(".step")).toHaveCount(4);
  await expect(card).toContainText(offset(7));
  await expect(card).toContainText(offset(4));
  return url;
}
export async function delayFlow(p: Page, rid: string) {
  const url = await schedule(p, undefined, rid);
  await p.getByRole("tab", { name: "風險與決策" }).click();
  await expect(p.locator(".delayImpact")).toContainText("可能延遲 3 天");
  await p.getByRole("tab", { name: "工作", exact: true }).click();
  const complete = p.getByRole("button", { name: "標記完成", exact: true });
  for (let i = 4; i > 0; i--) {
    await complete.and(p.locator(":enabled")).first().click();
    await expect(complete).toHaveCount(i - 1);
  }
  await p.getByRole("tab", { name: "總覽", exact: true }).click();
  await expect(p.locator(".projectStats")).toBeVisible();
  await expect(p.locator(".delayImpact")).toHaveCount(0);
  return url;
}
