<script setup lang="ts">
import { computed, ref } from "vue";
import Modal from "../Modal.vue";
import { useStore, type Data } from "../store";
import { useRc } from "./shared";

const props = defineProps<{ meeting: Data; action: Data; index: number }>();
const s = useStore(),
  { t } = s,
  { run } = useRc();
const board = ref<Data>(),
  loading = ref(false),
  saving = ref(false),
  error = ref("");
const mode = ref<"new" | "link">("new");
const title = ref(""),
  project = ref(""),
  assignee = ref(""),
  due = ref(""),
  existing = ref("");
const members = computed<Data[]>(
  () => board.value?.members.filter((m: Data) => m.role !== "Viewer") || [],
);
const options = computed<Data[]>(
  () =>
    board.value?.tasks.filter(
      (x: Data) => !project.value || project.value === x.project_id,
    ) || [],
);
const selected = computed(() =>
  options.value.find((x) => x.id === existing.value),
);
function member(id: string) {
  return members.value.find((m) => m.id === id)?.name || "—";
}
async function start() {
  if (loading.value) return;
  error.value = "";
  loading.value = true;
  try {
    board.value = await s.api("/tasks");
    project.value = props.meeting.project_id || "";
    title.value = props.action.task
      .replace(/^(?:待辦|行動|todo|action)\s*[:：]\s*/i, "")
      .replace(
        /(?:[,，。;；]|\s)+(?:負責人|期限|截止|owner|due)\s*[:：=].*$/i,
        "",
      )
      .trim()
      .slice(0, 200);
    due.value = props.action.due || "";
    const matches = members.value.filter((m) => m.name === props.action.owner);
    assignee.value = matches.length === 1 ? matches[0].id : "";
    existing.value = "";
    mode.value =
      props.action.status === "Done" ||
      options.value.some((x) => x.title === title.value)
        ? "link"
        : "new";
  } catch {
    error.value = t(
      "無法讀取任務，請稍後再試。",
      "Unable to load tasks. Please retry.",
    );
  } finally {
    loading.value = false;
  }
}
function close() {
  if (!saving.value) {
    board.value = undefined;
    error.value = "";
  }
}
async function save() {
  if (saving.value) return;
  saving.value = true;
  const linking = mode.value === "link";
  const path =
    "/meetings/" + props.meeting.id + "/actions/" + props.index + "/task";
  try {
    const result = await run(path, {
      confirm: true,
      project_id: project.value || null,
      ...(linking
        ? { task_id: existing.value }
        : {
            title: title.value.trim(),
            assignee_id: assignee.value,
            due: due.value,
          }),
    });
    if (result) board.value = undefined;
    else
      error.value = t(
        "未完成，請核對專案、負責人和期限，或重新整理。",
        "Check project, owner and date, or refresh.",
      );
  } finally {
    saving.value = false;
  }
}
</script>
<template>
  <button type="button" :disabled="loading" @click="start">
    {{ t("追蹤任務", "Track task") }}
  </button>
  <small v-if="!board && error" role="alert">{{ error }}</small>
  <Modal
    v-if="board"
    :title="t('追蹤會議待辦', 'Track meeting action')"
    @close="close"
  >
    <form class="col followTask" @submit.prevent="save">
      <p class="soft">{{ action.task }}</p>
      <div class="row wrap" v-if="action.status !== 'Done'">
        <button
          type="button"
          :aria-pressed="mode === 'new'"
          :class="{ chosen: mode === 'new' }"
          @click="mode = 'new'"
        >
          {{ t("新增任務", "New task") }}
        </button>
        <button
          type="button"
          :aria-pressed="mode === 'link'"
          :class="{ chosen: mode === 'link' }"
          @click="mode = 'link'"
        >
          {{ t("連到既有任務", "Link existing task") }}
        </button>
      </div>
      <label
        >{{ t("專案", "Project") }}
        <select
          v-model="project"
          :disabled="!!meeting.project_id"
          @change="existing = ''"
        >
          <option value="">
            {{
              mode === "new"
                ? t("獨立任務", "Standalone task")
                : t("全部專案", "All projects")
            }}
          </option>
          <option v-for="(name, key) in board.projects" :key="key" :value="key">
            {{ name }}
          </option>
        </select>
      </label>
      <template v-if="mode === 'new'">
        <label
          >{{ t("任務名稱", "Task title")
          }}<input required maxlength="200" v-model="title"
        /></label>
        <label
          >{{ t("負責人", "Assignee") }}
          <select required v-model="assignee">
            <option value="" disabled>
              {{ t("請選擇負責人", "Select an assignee") }}
            </option>
            <option v-for="m of members" :key="m.id" :value="m.id">
              {{ m.name }}
            </option>
          </select>
        </label>
        <label
          >{{ t("截止日", "Due date")
          }}<input type="date" required v-model="due"
        /></label>
        <small>{{
          t(
            "團隊會看到以上任務欄位。請先移除私人內容，會議原文不會附上。",
            "Check the fields above for private details. The team will see them. Meeting notes stay private.",
          )
        }}</small>
      </template>
      <template v-else>
        <label v-if="options.length"
          >{{ t("選擇任務", "Select task") }}
          <select required v-model="existing">
            <option disabled value="">
              {{ t("請選擇", "Choose a task") }}
            </option>
            <option v-for="x of options" :key="x.id" :value="x.id">
              {{ x.title }} · {{ member(x.assignee_id) }} · {{ x.due || "—" }}
            </option>
          </select>
        </label>
        <p v-else>
          {{ t("目前沒有可連結的任務。", "No tasks available to link.") }}
        </p>
        <small>{{
          t(
            "只在私人會議顯示任務進度，團隊任務不會變更。",
            "Show progress in your private notes. The team task stays unchanged.",
          )
        }}</small>
      </template>
      <p v-if="error" role="alert" class="warn">{{ error }}</p>
      <div class="row wrap">
        <button
          class="primary"
          :disabled="
            saving ||
            (mode === 'link' ? !selected : !title.trim() || !assignee || !due)
          "
        >
          {{
            mode === "link"
              ? t("確認連結", "Confirm link")
              : t("確認建立團隊任務", "Create team task")
          }}
        </button>
        <button type="button" @click="close" :disabled="saving">
          {{ t("取消", "Cancel") }}
        </button>
      </div>
    </form>
  </Modal>
</template>
<style scoped>
.followTask {
  min-width: 0;
  max-width: min(540px, 78vw);
  overflow-wrap: anywhere;
}
.followTask select,
.followTask input {
  width: 100%;
  min-width: 0;
  max-width: 100%;
}
.followTask label {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 5px;
}
</style>
