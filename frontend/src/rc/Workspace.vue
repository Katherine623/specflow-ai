<script setup lang="ts">
import {
  computed,
  ref,
  onMounted,
  provide,
  watch,
  defineAsyncComponent,
} from "vue";
import { useRoute, useRouter } from "vue-router";
import { RefreshCw, LoaderCircle } from "lucide-vue-next";
import { useStore, numberId, type Data } from "../store";
import { menu, allowed } from "./nav";
import { key } from "./shared";
const s = useStore(),
  { t } = s,
  route = useRoute(),
  router = useRouter(),
  page = route.path.slice(1);
const titles = menu.find((x) => x[0] === route.path)!;
const quality = ["tests", "defects", "sit", "uat"].includes(page);
const required = quality || page === "impact";
const scoped =
  required ||
  ["github", "ci", "trace", "copilot", "risks", "tasks"].includes(page);
const endpoints: Record<string, string> = {
  github: "repos",
  tasks: "tasks",
  evaluation: "evaluation",
  demo: "",
  copilot: "",
};
const widgets = {
  dev: defineAsyncComponent(() => import("./Development.vue")),
  quality: defineAsyncComponent(() => import("./Quality.vue")),
  trace: defineAsyncComponent(() => import("./Trace.vue")),
  sources: defineAsyncComponent(() => import("./Sources.vue")),
  intel: defineAsyncComponent(() => import("./Intelligence.vue")),
  tasks: defineAsyncComponent(() => import("./Tasks.vue")),
  overview: defineAsyncComponent(() => import("./Overview.vue")),
};
const widget =
  page === "tasks"
    ? widgets.tasks
    : quality
      ? widgets.quality
      : ["github", "ci"].includes(page)
        ? widgets.dev
        : ["impact", "trace"].includes(page)
          ? widgets.trace
          : ["crm", "meetings", "knowledge", "integrations"].includes(page)
            ? widgets.sources
            : ["copilot", "risks"].includes(page)
              ? widgets.intel
              : widgets.overview;
const items = ref<Data[]>([]),
  rid = ref(String(route.query.rid || "")),
  data = ref<Data>({}),
  query = ref<Data>({}),
  busy = ref(true),
  submitting = ref(false),
  error = ref(""),
  workspace = ref<Data>({});
const r = computed(() => items.value.find((x) => x.id === rid.value));
const target = computed(() => ({
  requirement_id: rid.value,
  version_id: r.value?.vid,
}));
const url = computed(() => {
  const name = quality
    ? "quality/" + rid.value
    : page === "impact"
      ? "impact/" + rid.value
      : (endpoints[page] ?? page);
  const params = new URLSearchParams();
  if (page === "trace" && rid.value) params.set("rid", rid.value);
  if (["reports", "risks", "tasks"].includes(page))
    params.set("en", String(s.en));
  for (const [k, v] of Object.entries(query.value)) if (v) params.set(k, v);
  return name ? "/" + name + "?" + params.toString() : "";
});
let seq = 0;
async function fetchData() {
  const id = ++seq;
  busy.value = true;
  error.value = "";
  try {
    const value =
      url.value && (!required || r.value)
        ? await s.api(url.value)
        : workspace.value;
    if (seq === id)
      data.value = Array.isArray(value) ? { items: value } : value;
  } catch {
    if (seq === id) error.value = s.error;
  } finally {
    if (seq === id) busy.value = false;
  }
}
async function refresh() {
  busy.value = true;
  try {
    workspace.value = await s.api("/workspace");
    items.value = workspace.value.items;
    if (!r.value) rid.value = required ? items.value[0]?.id || "" : "";
    await fetchData();
  } catch {
    error.value = s.error;
    busy.value = false;
  }
}
async function run(path: string, body: Data = {}, method = "POST") {
  if (submitting.value) return;
  submitting.value = true;
  try {
    const x = await s.api(path, method, body);
    await refresh();
    if (x.ok === false)
      s.error = t("同步失敗，請檢查歷史紀錄", "Sync failed. Check history.");
    else s.success(t("已更新", "Updated"));
    return x;
  } catch {
    return null;
  } finally {
    submitting.value = false;
  }
}
function select() {
  query.value = {};
  router.replace({ query: rid.value ? { rid: rid.value } : {} });
  fetchData();
}
watch(
  () => s.en,
  () => {
    if (["reports", "risks", "tasks"].includes(page)) fetchData();
  },
);
provide(key, {
  items,
  r,
  rid,
  data,
  page,
  target,
  refresh,
  run,
  url,
  query,
  fetchData,
});
const permitted = allowed(route.path, s.me!.role, !!s.me?.demo);
onMounted(() => {
  if (permitted) refresh();
});
</script>
<template>
  <div class="rc">
    <div class="pageHead row between wrap">
      <div>
        <p class="rcEyebrow">
          {{ workspace.demo ? "DEMO · " : "" }}SPECFLOW / {{ titles[2] }}
        </p>
        <h1>{{ t(titles[1], titles[2]) }}</h1>
      </div>
      <div class="row wrap noPrint" v-if="permitted">
        <RouterLink v-if="r" class="link" :to="'/requirements/' + rid"
          >{{ numberId(r.number) }} ↗</RouterLink
        >
        <select
          v-if="scoped"
          v-model="rid"
          @change="select"
          aria-label="Requirement"
        >
          <option v-if="!required" value="">
            {{ t("所有需求", "All requests") }}
          </option>
          <option v-for="x in items" :key="x.id" :value="x.id">
            {{ numberId(x.number) }} · {{ x.title }} · v{{ x.version }}
          </option>
        </select>
        <button aria-label="Refresh" :disabled="busy" @click="refresh">
          <RefreshCw :class="{ spin: busy }" />
        </button>
      </div>
    </div>
    <p v-if="!permitted" class="warn">{{ t("無權檢視", "Access denied") }}</p>
    <p v-else-if="error" class="warn">
      {{ error }} <button @click="refresh">{{ t("重新載入", "Retry") }}</button>
    </p>
    <div v-else-if="busy && !Object.keys(data).length" class="empty">
      <LoaderCircle class="spin" />{{ t("載入中", "Loading") }}
    </div>
    <p v-else-if="required && !r" class="empty">
      {{ t("請先新增需求", "Create a request first") }}
    </p>
    <fieldset v-else :disabled="busy || submitting" :aria-busy="busy">
      <component :is="widget" :key="rid" />
    </fieldset>
  </div>
</template>
