<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { useStore, type Data } from "../store";
import { readinessChecks, readinessLink } from "./brief";
const props = defineProps<{ project: Data; records: Data[] }>();
const s = useStore(),
  { t } = s,
  selected = ref<string[]>([]),
  result = ref<Data>(),
  busy = ref(false),
  error = ref("");
const open = computed(() =>
  readinessChecks(result.value, s.en).filter((x) => !x.ready),
);
watch([selected, () => props.project], () => {
  result.value = undefined;
  error.value = "";
});
async function review() {
  const project = props.project;
  busy.value = true;
  result.value = undefined;
  error.value = "";
  try {
    const response = await s.api("/briefing/release-preview", "POST", {
      project_id: project.project_id,
      requirements: selected.value,
    });
    if (project === props.project) result.value = response;
  } catch {
    error.value =
      s.error || t("請重新核對範圍。", "Review the selected requests.");
  } finally {
    busy.value = false;
  }
}
</script>
<template>
  <details class="batch">
    <summary>{{ t("分批發布試算", "Check a smaller release") }}</summary>
    <p>
      {{
        t(
          "選擇本批需求，一併檢查共用工作及前置任務。試算不會變更下方的整案發布條件。",
          "Include shared tasks and prerequisites for selected requests. This preview preserves all project release checks below.",
        )
      }}
    </p>
    <form @submit.prevent="review">
      <label v-for="row of records" :key="row.id"
        ><input
          type="checkbox"
          :value="row.id"
          v-model="selected"
          :disabled="busy"
        />REQ-{{ String(row.number).padStart(4, "0") }} ·
        {{ s.displayName(row.title) }}</label
      >
      <button :disabled="busy || !selected.length || selected.length > 200">
        {{ t("檢查本批需求", "Check selection") }} · {{ selected.length }} /
        {{ records.length }}
      </button>
      <small v-if="selected.length > 200">{{
        t("每次最多選擇 200 筆。", "Select up to 200 requests.")
      }}</small>
    </form>
    <div v-if="error" role="alert">{{ error }}</div>
    <div v-if="result" role="status" class="findings">
      <b>{{ t("待處理條件", "Outstanding checks") }} · {{ open.length }}</b>
      <p>
        {{ t("未納入的需求", "Excluded requests") }} {{ result.excluded }} ·
        {{ t("共用工作", "Shared tasks") }} {{ result.shared }} ·
        {{ t("其他需求的前置任務", "Prerequisites outside this batch") }}
        {{ result.prerequisites.length }}
      </p>
      <RouterLink
        v-for="task of result.prerequisites"
        :key="task.id"
        :to="{ path: '/tasks', query: { task: task.id } }"
      >
        {{ task.title }} ·
        {{ task.done ? t("已完成", "Done") : t("未完成", "Open") }} →
      </RouterLink>
      <div v-for="c of open" :key="c.key">
        <RouterLink
          v-if="c.rid || c.task_id"
          :to="readinessLink(c, project.name)"
          >{{ c.label }} · {{ c.detail }} →</RouterLink
        >
        <span v-else>{{ c.label }} · {{ c.detail }}</span>
      </div>
    </div>
  </details>
</template>
<style scoped>
.batch {
  border: 1px solid var(--line);
  border-radius: 10px;
  padding: 14px;
  margin: 12px 0;
  overflow-wrap: anywhere;
}
summary {
  font-weight: 600;
  color: var(--navy);
}
p {
  line-height: 1.55;
  color: var(--muted);
}
.batch label {
  display: flex;
  flex-direction: row;
  justify-content: flex-start;
  text-align: left;
  gap: 10px;
  align-items: center;
  padding: 7px 0;
}
input[type="checkbox"] {
  flex: none;
  width: 16px;
  height: 16px;
}
button {
  margin-top: 10px;
}
.findings {
  display: grid;
  gap: 10px;
  border-top: 1px solid var(--line);
  margin-top: 14px;
  padding-top: 14px;
}
.findings p {
  margin: 0;
}
</style>
