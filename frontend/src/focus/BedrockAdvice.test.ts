import { mount, flushPromises } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { expect, it, vi } from "vitest";
import BedrockAdvice from "./BedrockAdvice.vue";
import { useStore } from "../store";
import { previewText } from "./advicePreview";

it("送出前保留每一筆事實、換行、數字與未知值", () => {
  expect(
    previewText(
      [{ title: "報表\n驗收", days: 0, blocked: false, finish: null }],
      false,
    ),
  ).toBe("• 標題 · 報表\n驗收　預估延期天數 · 0　受阻 · 否　預計完成 · —");
  expect(previewText({ due: "Tomorrow" }, true)).toBe("Due · Tomorrow");
});

it("只有私人站可以預覽，切換問題取消上一份預覽，失敗不會重送", async () => {
  setActivePinia(createPinia());
  const s = useStore();
  s.me = { role: "PM" };
  const api = vi
    .spyOn(s, "api")
    .mockResolvedValue({
      id: "job",
      context: { title: "<script>unsafe</script>" },
    });
  const wrapper = mount(BedrockAdvice, {
    props: { label: "詢問", request: { kind: "assistant", question: "Q" } },
  });
  expect(wrapper.find("button").exists()).toBe(false);
  s.me = { role: "PM", owner_bedrock: true };
  await flushPromises();
  await wrapper.get("button").trigger("click");
  await flushPromises();
  expect(api).toHaveBeenCalledTimes(1);
  expect(wrapper.find("script").exists()).toBe(false);
  await wrapper.setProps({ request: { kind: "assistant", question: "Q2" } });
  expect(wrapper.find("section").exists()).toBe(false);
  await wrapper.get("button").trigger("click");
  await flushPromises();
  api.mockRejectedValueOnce(new Error("Timeout"));
  await wrapper.get("section button").trigger("click");
  await flushPromises();
  expect(api).toHaveBeenCalledTimes(3);
  expect(wrapper.get('[role="alert"]').text()).toContain("不會自動重送");
  wrapper.unmount();
});
