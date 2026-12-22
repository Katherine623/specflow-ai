<script setup lang="ts">
import BedrockAdvice from "../focus/BedrockAdvice.vue";
import { ref, computed, onMounted, onBeforeUnmount, watch } from "vue";
import { useRouter } from "vue-router";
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
    compact?: boolean;
  }>(),
  s = useStore(),
  { t } = s;
const emit = defineEmits(["select"]);
const selected = ref(false);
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
const datesToCheck = computed(() =>
  (brief.value?.projects || []).filter(
    (x: Data) =>
      (!props.project || x.name === props.project) &&
      (!props.rid || entries.value.some((e: Data) => e.project === x.name)) &&
      x.delay &&
      x.delay.days !== 0,
  ),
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
const edited = ref(false);
const reportProject = ref("");
const pendingWeek = ref(false);
const reportStart = ref(""),
  reportEnd = ref("");
const dateChanged = computed(
  () =>
    week.value &&
    (start.value !== reportStart.value || end.value !== reportEnd.value),
);
function leaveDraft() {
  return (
    !edited.value ||
    window.confirm(
      t(
        "週報有未儲存的修改。確定要捨棄並離開嗎？",
        "Discard the unsaved weekly report edits and leave?",
      ),
    )
  );
}
function resetForQuestion() {
  if (!leaveDraft()) return false;
  selected.value = false;
  ++seq;
  pendingWeek.value = false;
  edited.value = false;
  error.value = false;
  risks.value = false;
  showWeek.value = false;
  return true;
}
function switchView(showRisks: boolean) {
  if (!resetForQuestion()) return;
  emit("select");
  selected.value = true;
  risks.value = showRisks;
  if (!showRisks || !brief.value) void load();
}
function confirmUnload(event: BeforeUnloadEvent) {
  event.preventDefault();
  event.returnValue = "";
}
watch(edited, (dirty) => {
  if (dirty) window.addEventListener("beforeunload", confirmUnload);
  else window.removeEventListener("beforeunload", confirmUnload);
});
const offGuard = useRouter()?.beforeEach(() => leaveDraft());
onBeforeUnmount(() => {
  offGuard?.();
  window.removeEventListener("beforeunload", confirmUnload);
});
defineExpose({ leaveDraft, resetForQuestion });
async function generate() {
  if (
    edited.value &&
    !window.confirm(
      t(
        "重新產生週報會取代手動修改，要繼續嗎？",
        "Replace your edits with a new report?",
      ),
    )
  ) {
    chosen.value = reportProject.value;
    start.value = reportStart.value;
    end.value = reportEnd.value;
    return;
  }
  emit("select");
  const requested = {
    project: chosen.value,
    start: start.value,
    end: end.value,
  };
  pendingWeek.value = true;
  risks.value = false;
  showWeek.value = true;
  error.value = false;
  const id = ++seq;
  try {
    const doc = await s.api(
      "/briefing/weekly?project=" +
        encodeURIComponent(chosen.value) +
        (start.value ? "&start=" + start.value : "") +
        (end.value ? "&end=" + end.value : ""),
    );
    if (id !== seq) return;
    reportProject.value = requested.project;
    reportStart.value = requested.start;
    reportEnd.value = requested.end;
    edited.value = false;
    editing.value = false;
    week.value = doc;
  } catch {
    if (id !== seq) return;
    chosen.value = reportProject.value;
    start.value = reportStart.value;
    end.value = reportEnd.value;
    error.value = true;
  } finally {
    if (id === seq) pendingWeek.value = false;
  }
}
function applyWeek(result: Data) {
  if (!week.value || dateChanged.value) return;
  if (
    edited.value &&
    !window.confirm(
      t("取代已編輯的中英文草稿？", "Replace your edited drafts?"),
    )
  )
    return;
  Object.assign(week.value, { zh: result.zh, en: result.en, bedrock: true });
  edited.value = true;
  editing.value = true;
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
  <div v-if="!compact || !weekly" class="copilotActions">
    <RouterLink
      v-if="!compact"
      :to="rid ? '/requirements/' + rid : s.canEdit ? '/new' : '/requirements'"
      class="btn"
      ><FileText />{{ t("需求分析", "Analyze requirements") }}</RouterLink
    >
    <RouterLink
      v-if="!compact || rid"
      :to="rid ? '/impact?rid=' + rid : '/impact'"
      class="btn"
      ><GitCompareArrows />{{ t("變更影響分析", "Assess changes") }}</RouterLink
    >
    <button
      :aria-pressed="(!compact || selected) && !showWeek && !risks"
      @click="switchView(false)"
    >
      <Sun />{{ t("今日工作建議", "Daily priorities") }}
    </button>
    <button :aria-pressed="risks" @click="switchView(true)">
      {{ t("哪些專案可能延期？", "Which projects might slip?") }}
    </button>
    <button :disabled="pendingWeek" :aria-pressed="showWeek" @click="generate">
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
  <button v-if="error && weekly && !brief" @click="load">
    {{ t("重新載入", "Retry") }}
  </button>
  <section
    v-if="showWeek"
    class="panel col weekPane"
    :inert="pendingWeek"
    :aria-busy="pendingWeek"
  >
    <div class="row between wrap">
      <h2 v-if="!compact || !weekly">{{ t("專案週報", "Weekly report") }}</h2>
      <select v-model="chosen" aria-label="Report project" @change="generate">
        <option value="">{{ t("全部專案", "All projects") }}</option>
        <option v-for="p in brief?.projects" :key="p.name">{{ p.name }}</option>
      </select>
    </div>
    <small v-if="dateChanged" class="warn" role="status">{{
      t(
        "日期已變更，請更新週報後再匯出。",
        "Update the report to apply your dates before exporting.",
      )
    }}</small>
    <small v-if="week" role="status"
      >{{ t("目前報告期間", "Report period") }} · {{ week.from }} –
      {{ week.to }}</small
    >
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
      <BedrockAdvice
        v-if="!dateChanged && !pendingWeek"
        :request="{
          kind: 'weekly',
          project: chosen || null,
          start: week.from,
          end: week.to,
        }"
        :label="
          t('用 Bedrock 撰寫中英文週報', 'Draft both languages with Bedrock')
        "
        :apply-label="t('採用中英文草稿', 'Use both drafts')"
        @apply="applyWeek"
      />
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
        <button :disabled="dateChanged" @click="copy">
          <Copy />{{ t("複製", "Copy") }}</button
        ><button class="primary" :disabled="dateChanged" @click="save">
          <Download />{{ t("下載週報", "Download") }}
        </button>
      </div>
      <div class="row wrap">
        <button @click="editing = !editing">
          {{
            editing ? t("預覽", "Preview") : t("編輯草稿", "Edit draft")
          }}</button><button :disabled="dateChanged" @click="pdf">
          {{ t("列印／匯出 PDF", "Print / Save PDF") }}
        </button>
      </div>
      <p v-if="edited" class="warn">
        {{
          t(
            "已編輯，關閉助手前請先複製或下載。",
            "Edits are temporary. Copy or download before closing.",
          )
        }}
      </p>
      <template v-if="editing">
        <textarea
          v-if="language !== 'en'"
          rows="12"
          v-model="week.zh"
          @input="edited = true"
          aria-label="中文草稿"
        /><textarea
          v-if="language !== 'zh'"
          rows="12"
          v-model="week.en"
          @input="edited = true"
          aria-label="English draft"
        />
      </template>
      <pre v-else>{{ draft }}</pre>
      <small v-if="week.bedrock"
        >Amazon Bedrock ·
        {{
          t(
            "發送前請核對數字與交期。",
            "Verify dates and figures before sharing.",
          )
        }}</small
      >
      <small v-else>{{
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
    <BedrockAdvice
      :request="{ kind: 'risk', rid: rid || null, project: project || null }"
      :label="t('用 Bedrock 分析風險', 'Assess risks with Bedrock')"
    />
    <p v-if="!datesToCheck.length">
      {{
        t(
          "目前沒有可列出的延期預估或待確認交期。",
          "No projected delays or unconfirmed dates to show.",
        )
      }}
    </p>
    <RouterLink
      v-for="p of datesToCheck"
      :key="p.name"
      :to="{ path: '/projects', query: { project: p.name } }"
      >{{ p.name }} ·
      {{
        p.delay.days === null
          ? t("交期待確認", "Date unconfirmed")
          : t(
              "可能延期 " + p.delay.days + " 天",
              "May slip by " + p.delay.days + " days",
            )
      }}
      →</RouterLink
    >
  </template>
  <Highlights
    v-else-if="brief && (!compact || selected)"
    :items="entries"
    :decisions="brief.decisions"
    :today="brief.today"
    :project="project"
    :rid="rid"
    :limit="5"
  />
  <small v-if="brief && (!compact || (selected && !showWeek))"
    >{{ t("資料更新", "Updated") }} ·
    {{ new Date(brief.generated).toLocaleString() }}</small
  >
</template>
