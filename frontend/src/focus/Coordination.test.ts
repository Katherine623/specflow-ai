import { mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { it, expect } from "vitest";
import Coordination from "./Coordination.vue";
import { useStore } from "../store";
it("無資料不佔用空間，決策收合仍顯示逾期數，工作連結使用識別碼", async () => {
  setActivePinia(createPinia());
  const s = useStore();
  const page = mount(Coordination, {
    props: { data: {} },
    global: {
      stubs: {
        RouterLink: {
          props: ["to"],
          template: '<a :data-query="JSON.stringify(to.query)"><slot/></a>',
        },
      },
    },
  });
  expect(page.find(".coord").exists()).toBe(false);
  await page.setProps({
    data: {
      today: "2026-12-21",
      decisions: [
        {
          id: "d",
          project: "報表",
          owner: "Joy",
          question: "先做哪項？",
          due: "2026-12-20",
          late: true,
        },
      ],
      overlaps: [
        {
          owner_id: "m",
          owner: "Joy",
          start: "2026-12-21",
          end: "2026-12-27",
          tasks: [
            {
              id: "w",
              title: "重測",
              project: "報表",
              target: "2026-12-25",
              forecast: true,
              due: "2026-12-22",
            },
          ],
        },
      ],
    },
  });
  expect(page.get(".requests").attributes("open")).toBeUndefined();
  expect(page.get(".requests summary").text()).toContain("已逾期 1");
  expect(page.get(".requests a").attributes("data-query")).toContain(
    '"decision":"d"',
  );
  expect(page.get(".overlaps a").attributes("data-query")).toContain(
    '"task":"w"',
  );
  expect(page.text()).toContain("已逾期");
  expect(page.text()).toContain("原訂");
  s.en = true;
  await page.vm.$nextTick();
  expect(page.text()).toContain("Cross-project deadlines");
  expect(page.text()).toContain("Overdue");
});

it("按成員識別碼彙整進行中的專案，同名不同人不合併", () => {
  setActivePinia(createPinia());
  const project = (id: string, owner: string, status = "active") => ({
    project_id: id,
    name: id,
    owners: ["Joy"],
    owner_id: owner,
    status,
  });
  const page = mount(Coordination, {
    props: {
      data: {
        projects: [
          project("SSO", "1"),
          project("CRM", "1"),
          project("Portal", "2"),
          project("CRM2", "2", "closed"),
        ],
      },
    },
    global: { stubs: { RouterLink: { template: "<a><slot/></a>" } } },
  });
  expect(page.findAll(".leadRow")).toHaveLength(1);
  expect(page.get(".leadRow").text()).toContain("2 個專案");
  expect(page.findAll(".leadRow a").map((x) => x.text())).toEqual([
    "SSO",
    "CRM",
  ]);
});
