import { createPinia, setActivePinia } from "pinia";
import { beforeEach, expect, it } from "vitest";
import { mount } from "@vue/test-utils";
import { blank, valid, useStore } from "./store";
import Badge from "./Badge.vue";
import Fields from "./Fields.vue";
beforeEach(() => setActivePinia(createPinia()));
it("rejects whitespace even when metadata is present", () => {
  const form = {
    ...blank(),
    title: "Feature",
    customer: "Co",
    project: "Platform",
    original: "   ",
  };
  expect(valid(form)).toBe(false);
  form.original = "Need export";
  expect(valid(form)).toBe(true);
});
it("binds all required fields", async () => {
  const model = blank();
  const w = mount(Fields, { props: { modelValue: model } });
  for (const k of ["customer", "project", "original", "title"])
    await w.get("[name=" + k + "]").setValue("A");
  expect(valid(model)).toBe(true);
});
it("renders localized statuses and switches language", async () => {
  const w = mount(Badge, { props: { value: "Pending Review" } });
  expect(w.text()).toBe("待審核");
  const store = useStore();
  store.en = true;
  await w.vm.$nextTick();
  expect(w.text()).toBe("Pending Review");
});
it("guards edit controls by role", () => {
  const store = useStore();
  for (const role of ["Viewer", "Engineer", "PM", "Admin"]) {
    store.me = { role };
    expect(store.canEdit).toBe(["PM", "Admin"].includes(role));
  }
});
