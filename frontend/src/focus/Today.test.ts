import { mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { expect, it } from "vitest";
import { useStore } from "../store";
import Today from "./Today.vue";
import BriefGrid from "./BriefGrid.vue";
it("指標只顯示符合的工作，切換個人待辦後可回到完整清單", async () => {
  setActivePinia(createPinia());
  const s = useStore();
  s.me = { name: "Jo Lee", role: "Viewer" };
  const page = mount(Today, {
    props: {
      data: {
        today: "2026-12-21",
        completed: 0,
        projects: [],
        items: [
          {
            id: "a",
            title: "部門名冊",
            confirm: true,
            mine: true,
            action: "review",
            url: "/a",
          },
          {
            id: "b",
            title: "匯出權限",
            accept: true,
            action: "accept",
            url: "/b",
          },
          {
            id: "c",
            title: "新功能",
            progress: true,
            action: "develop",
            url: "/c",
          },
        ],
      },
    },
    global: { stubs: { RouterLink: { template: "<a><slot/></a>" } } },
  });
  expect(page.find("h1").text()).toContain("Jo");
  expect(page.get(".queueMine").text()).toContain("需要我處理");
  expect(page.findAll(".dayItem")).toHaveLength(2);
  expect(page.text()).not.toContain("新增需求");
  await page.get("input").setValue(true);
  expect(page.findAll(".dayItem")).toHaveLength(1);
  await page.get(".progress").trigger("click");
  expect(page.get(".dayItem").text()).toContain("新功能");
  await page.get(".dayBack").trigger("click");
  expect(page.findAll(".dayItem")).toHaveLength(2);
});

it("已核准的需求依實際進度前往驗收或排除阻礙，名稱仍可開啟需求", () => {
  setActivePinia(createPinia());
  const page = mount(BriefGrid, {
    props: {
      items: [
        { id: "r1", title: "退款", status: "Approved" },
        { id: "r2", title: "停權", status: "Approved" },
        { id: "r3", title: "新草稿", status: "Draft" },
      ],
      followUps: new Map([
        ["r1", { status: "Approved", action: "accept", url: "/uat?rid=r1" }],
        [
          "r2",
          { status: "Approved", action: "blocked", url: "/tasks?task=w2" },
        ],
        ["r3", { status: "Approved", action: "accept", url: "/uat?rid=r3" }],
      ]),
    },
    global: {
      stubs: {
        RouterLink: { props: ["to"], template: '<a :href="to"><slot/></a>' },
      },
    },
  });
  const links = page.findAll(".nextLink");
  expect(links[0].text()).toContain("安排驗收");
  expect(links[1].text()).toContain("排除阻礙");
  expect(links.map((x) => x.attributes("href"))).toEqual([
    "/uat?rid=r1",
    "/tasks?task=w2",
    "/requirements/r3",
  ]);
  expect(page.get(".reqLink").attributes("href")).toBe("/requirements/r1");
});

it("顯示可追蹤原因、影響、負責人和下一步的交付風險", () => {
  setActivePinia(createPinia());
  const page = mount(Today, {
    props: {
      data: {
        today: "2026-12-21",
        completed: 0,
        projects: [
          {
            project_id: "p1",
            name: "SSO",
            owners: ["Eric"],
            risk: "High",
            reason: "blocked",
            action: "blocked",
            late: false,
            waiting: 0,
          },
          {
            project_id: "p2",
            name: "Reports",
            owners: ["Alex"],
            risk: "Medium",
            reason: "clarify",
            action: "clarify",
            late: false,
            waiting: 1,
          },
        ],
        items: [
          {
            id: "blocked",
            title: "停權驗證",
            project: "SSO",
            owner: "Eric",
            risk: "High",
            blocked: true,
            reason: "blocked",
            action: "blocked",
            url: "/tasks?task=blocked",
          },
          {
            id: "decision",
            title: "代理下載範圍",
            project: "Reports",
            owner: "Alex",
            risk: "Medium",
            confirm: true,
            reason: "clarify",
            action: "clarify",
            url: "/requirements/decision",
          },
        ],
      },
    },
    global: { stubs: { RouterLink: { template: "<a><slot/></a>" } } },
  });
  expect(page.find(".deliveryHealth").text()).toContain("今天先注意的專案");
  expect(page.findAll(".healthCard")).toHaveLength(2);
  expect(page.text()).toContain("後續工作可能必須等待阻礙排除");
  expect(page.text()).toContain("Eric");
  expect(page.text()).toContain("確認客戶需求");
});
