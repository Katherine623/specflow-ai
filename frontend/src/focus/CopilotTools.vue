<script setup lang="ts">
import { ref, computed, onMounted } from "vue";
import { useStore, type Data } from "../store";
import {
  FileText,
  GitCompareArrows,
  Sun,
  CalendarDays,
  Download,
  Copy,
} from "lucide-vue-next";
import Highlights from "./Highlights.vue";
const props = defineProps<{
    rid: string;
    project?: string;
    weekly?: boolean;
  }>(),
  s = useStore(),
  { t } = s;
const brief = ref<Data>(),
  week = ref<Data>(),
  language = ref(s.en ? "en" : "zh"),
  chosen = ref(props.project || ""),
  error = ref(false),
  showWeek = ref(false),
  risks = ref(false),
  start = ref(""),
  end = ref(""),
  editing = ref(false);
function pdf() {
  const w = window.open("", "_blank");
  if (!w) return;
  w.opener = null;
  w.document.title = "SpecFlow";
  const pre = w.document.createElement("pre");
  pre.style.cssText =
    "white-space:pre-wrap;overflow-wrap:anywhere;font:14px/1.7 sans-serif";
  pre.textContent = draft.value;
  w.document.body.appendChild(pre);
  w.print();
}
const entries = computed(
  () =>
    brief.value?.items.filter(
      (x: Data) =>
        (!props.rid || x.id === props.rid) &&
        (!props.project || x.project === props.project),
    ) || [],
);
const draft = computed(() =>
  !week.value
    ? ""
    : language.value === "both"
      ? week.value.zh + "\n\n" + week.value.en
      : week.value[language.value],
);
async function load() {
  error.value = false;
  try {
    brief.value = await s.api("/briefing");
    if (props.rid && !chosen.value)
      chosen.value = entries.value[0]?.project || "";
    if (props.weekly) await generate();
  } catch {
    error.value = true;
  }
}
onMounted(load);
let seq = 0;
async function generate() {
  risks.value = false;
  editing.value = false;
  showWeek.value = true;
  week.value = undefined;
  error.value = false;
  const id = ++seq;
  try {
    const doc = await s.api(
      "/briefing/weekly?project=" +
        encodeURIComponent(chosen.value) +
        (start.value ? "&start=" + start.value : "") +
        (end.value ? "&end=" + end.value : ""),
    );
    if (id === seq) week.value = doc;
  } catch {
    if (id === seq) error.value = true;
  }
}
async function copy() {
  try {
    await navigator.clipboard.writeText(draft.value);
    s.success(t("已複製週報", "Weekly report copied"));
  } catch {
    s.error = t(
      "請選取週報文字後複製。",
      "Please select and copy the report text.",
    );
  }
}
function save() {
  const a = document.createElement("a");
  a.download = "SpecFlow-" + week.value!.to + "-" + language.value + ".txt";
  a.href = URL.createObjectURL(
    new Blob([draft.value], { type: "text/plain;charset=utf-8" }),
  );
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 5000);
}
</script>
<template>
  <div class="copilotActions">
    <RouterLink
      :to="rid ? '/requirements/' + rid : s.canEdit ? '/new' : '/requirements'"
      class="btn"
      ><FileText />{{ t("需求分析", "Analyze requirements") }}</RouterLink
    >
    <RouterLink :to="rid ? '/impact?rid=' + rid : '/impact'" class="btn"
      ><GitCompareArrows />{{ t("變更影響分析", "Assess changes") }}</RouterLink
    >
    <button
      :aria-pressed="!showWeek"
      @click="
        risks = false;
        showWeek = false;
        load();
      "
    >
      <Sun />{{ t("今日工作建議", "Daily priorities") }}
    </button>
    <button
      @click="
        risks = true;
        showWeek = false;
      "
    >
      {{ t("哪些專案可能延期？", "Which projects are at risk?") }}
    </button>
    <button :aria-pressed="showWeek" @click="generate">
      <CalendarDays />{{ t("產生中英文週報", "Bilingual weekly report") }}
    </button>
  </div>
  <p v-if="error" class="warn">
    {{
      t(
        "無法讀取資料，請重新選擇功能。",
        "Unable to read data. Please try again.",
      )
    }}
  </p>
  <section v-if="showWeek" class="panel col weekPane">
    <div class="row between wrap">
      <h2>{{ t("最近七天的週報", "Last seven days") }}</h2>
      <select v-model="chosen" aria-label="Report project" @change="generate">
        <option value="">{{ t("全部專案", "All projects") }}</option>
        <option v-for="p in brief?.projects" :key="p.name">{{ p.name }}</option>
      </select>
    </div>
    <form class="row wrap" @submit.prevent="generate">
      <label
        >{{ t("開始", "From")
        }}<input
          aria-label="From"
          type="date"
          v-model="start"
          :max="end || brief?.today" /></label
      ><label
        >{{ t("結束", "To")
        }}<input
          type="date"
          aria-label="To"
          v-model="end"
          :max="brief?.today"
          :min="start" /></label
      ><button>{{ t("更新週報", "Generate") }}</button>
    </form>
    <template v-if="week?.has_data">
      <div class="row wrap">
        <button
          v-for="[k, n] in [
            ['zh', '繁體中文'],
            ['en', 'English'],
            ['both', t('中英並列', 'Both')],
          ]"
          :key="k"
          :aria-pressed="language === k"
          @click="language = k"
        >
          {{ n }}
        </button>
        <button @click="copy"><Copy />{{ t("複製", "Copy") }}</button
        ><button class="primary" @click="save">
          <Download />{{ t("下載週報", "Download") }}
        </button>
      </div>
      <div class="row wrap">
        <button @click="editing = !editing">
          {{
            editing ? t("預覽", "Preview") : t("編輯草稿", "Edit draft")
          }}</button><button @click="pdf">
          {{ t("列印／匯出 PDF", "Print / Save PDF") }}
        </button>
      </div>
      <template v-if="editing">
        <textarea
          v-if="language !== 'en'"
          rows="12"
          v-model="week.zh"
          aria-label="中文草稿"
        /><textarea
          v-if="language !== 'zh'"
          rows="12"
          v-model="week.en"
          aria-label="English draft"
        />
      </template>
      <pre v-else>{{ draft }}</pre>
      <small>{{
        t(
          "依專案紀錄在本機整理，保留原始名稱。發送前請核對數字與交期。",
          "Prepared locally from project records. Source names are preserved. Check dates and counts before sharing.",
        )
      }}</small>
    </template>
    <p v-else-if="week">
      {{ t("還沒有可整理的專案資料。", "No project records to report yet.") }}
    </p>
  </section>
  <template v-else-if="brief && risks">
    <p v-if="!brief.projects.some((x: Data) => x.risk === 'High')">
      {{ t("沒有高風險紀錄。", "No high-risk records.") }}
    </p>
    <RouterLink
      v-for="p of brief.projects.filter((x: Data) => x.risk === 'High')"
      :key="p.name"
      :to="{ path: '/projects', query: { project: p.name } }"
      >{{ p.name }} ·
      {{
        p.late
          ? t("專案或里程碑逾期", "Past target")
          : t("檢查風險與前置工作", "Review risks and dependencies")
      }}
      →</RouterLink
    >
  </template>
  <Highlights v-else-if="brief" :items="entries" :limit="5" />
  <small v-if="brief"
    >{{ t("資料更新", "Updated") }} ·
    {{ new Date(brief.generated).toLocaleString() }}</small
  >
</template>
