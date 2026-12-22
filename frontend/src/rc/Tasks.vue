<script setup lang="ts">
import { computed, ref, onMounted } from "vue";
import { useRoute } from "vue-router";
import { useRc } from "./shared";
import { useStore, type Data, numberId } from "../store";
import { Plus, CalendarDays, ArrowUpRight, Clock3 } from "lucide-vue-next";
import { stamp } from "../delivery";
const { data: d, items, run, rid } = useRc(),
  s = useStore(),
  { t } = s;
const selected = ref<Data>(),
  history = ref<Data[]>([]),
  comment = ref(""),
  filter = ref(String(useRoute().query.view || "all")),
  q = ref(""),
  owner = ref("");
const waitingOn = computed(() =>
  (d.value.tasks || []).filter((v: Data) =>
    selected.value?.waiting_for?.includes(v.id),
  ),
);
const waitingForMe = computed(() =>
  (d.value.tasks || []).filter((v: Data) =>
    v.waiting_for?.includes(selected.value?.id),
  ),
);
const taskId = useRoute().query.task;
const unavailable = computed(
  () =>
    taskId !== undefined &&
    !(d.value.tasks || []).some(
      (x: Data) =>
        x.id === taskId && (!rid.value || rid.value === x.requirement_id),
    ),
);
onMounted(() => {
  const target = d.value.tasks?.find((x: Data) => x.id === taskId);
  if (target && !unavailable.value) open(target);
});
const states = computed<Record<string, string>>(() => ({
  todo: t("待處理", "To do"),
  doing: t("進行中", "In progress"),
  blocked: t("受阻", "Blocked"),
  done: t("已完成", "Done"),
}));
const priorities = computed<Record<string, string>>(() => ({
  normal: t("一般", "Normal"),
  high: t("優先", "High"),
  urgent: t("緊急", "Urgent"),
}));
const labels = computed<Record<string, string>>(() => ({
  title: t("任務", "Task"),
  status: t("狀態", "Status"),
  assignee_id: t("負責人", "Assignee"),
  due: t("截止日", "Due date"),
  priority: t("優先順序", "Priority"),
  detail: t("說明", "Description"),
}));
function name(id: string) {
  return d.value.members?.find((x: Data) => x.id === id)?.name || "—";
}
function display(k: string, v: string) {
  return !v
    ? "—"
    : k === "assignee_id"
      ? name(v)
      : k === "status"
        ? states.value[v]
        : k === "priority"
          ? priorities.value[v]
          : v;
}
const scoped = computed<Data[]>(() =>
  d.value.tasks.filter(
    (x: Data) =>
      (!rid.value || x.requirement_id === rid.value) &&
      (!owner.value || x.assignee_id === owner.value) &&
      [
        x.title,
        x.detail,
        x.requirement,
        x.project,
        name(x.assignee_id),
        x.number && numberId(x.number),
      ]
        .join(" ")
        .toLowerCase()
        .includes(q.value.toLowerCase().trim()),
  ),
);
const filters = computed(() => [
  { key: "all", title: t("全部", "All"), list: scoped.value },
  {
    key: "mine",
    title: t("指派給我", "Assigned to me"),
    list: scoped.value.filter(
      (x) => x.assignee_id === s.me?.id && x.status !== "done",
    ),
  },
  {
    key: "due",
    title: t("今日到期", "Due today"),
    list: scoped.value.filter(
      (x) => x.due === d.value.today && x.status !== "done",
    ),
  },
  {
    key: "overdue",
    title: t("已逾期", "Overdue"),
    list: scoped.value.filter((x) => x.overdue > 0),
  },
  {
    key: "done",
    title: states.value.done,
    list: scoped.value.filter((x) => x.status === "done"),
  },
  {
    key: "blocked",
    title: t("受阻或等待前置", "Blocked or waiting"),
    list: scoped.value.filter(
      (x) => x.status === "blocked" || x.waiting_for?.length,
    ),
  },
]);
const visible = computed(
  () => filters.value.find((x) => x.key === filter.value)?.list || scoped.value,
);
function lane(k: string) {
  return visible.value
    .filter((x) => x.status === k)
    .sort(
      (a, b) =>
        b.overdue - a.overdue ||
        (a.due || "9999").localeCompare(b.due || "9999"),
    );
}
const canUpdate = computed(
  () =>
    s.canEdit ||
    (s.me?.role === "Engineer" && s.me.id === selected.value?.assignee_id),
);
function start() {
  selected.value = {
    title: "",
    detail: "",
    status: "todo",
    due: "",
    priority: "normal",
    assignee_id: s.me?.id,
    requirement_id: rid.value || "",
  };
  history.value = [];
  comment.value = "";
}
const historyError = ref(false);
async function open(x: Data) {
  historyError.value = false;
  selected.value = { ...x };
  comment.value = "";
  history.value = [];
  try {
    const entries = await s.api("/tasks/" + x.id + "/history");
    if (selected.value?.id === x.id) history.value = entries;
  } catch {
    if (selected.value?.id === x.id) historyError.value = true;
  }
}
async function save() {
  const x = selected.value!;
  const patch: Data = { revision: x.revision, comment: comment.value };
  const original = d.value.tasks.find((v: Data) => v.id === x.id);
  for (const k of Object.keys(labels.value)) {
    if ((s.canEdit || k === "status") && original && x[k] !== original[k])
      patch[k] = k === "due" && !x[k] ? null : x[k];
  }
  const result = x.id
    ? await run("/tasks/" + x.id, patch, "PATCH")
    : await run("/tasks", {
        title: x.title,
        detail: x.detail,
        due: x.due || null,
        priority: x.priority,
        requirement_id: x.requirement_id || null,
        assignee_id: x.assignee_id,
      });
  if (result) {
    if (!x.id) {
      filter.value = "all";
      owner.value = "";
      q.value = "";
    }
    selected.value = undefined;
  }
}
</script>
<template>
  <section v-if="unavailable" class="panel col" role="alert">
    <strong>{{
      t(
        "無法開啟這項任務，請確認連結和工作區。",
        "Task unavailable. Check your link and workspace.",
      )
    }}</strong>
    <RouterLink to="/tasks" class="link"
      >{{ t("回任務看板", "Back to tasks") }} →</RouterLink
    >
  </section>
  <template v-else>
    <section class="panel col">
      <div class="row between">
        <div class="row">
          <label class="navSearch"
            ><input
              type="search"
              :placeholder="
                t('搜尋任務、專案、負責人或需求', 'Search team tasks')
              "
              v-model="q"
          /></label>
          <select v-model="owner" aria-label="Filter assignee">
            <option value="">{{ t("全部負責人", "All assignees") }}</option>
            <option v-for="m in d.members" :key="m.id" :value="m.id">
              {{ m.name }}
            </option>
          </select>
        </div>
        <button v-if="s.canEdit" class="primary" @click="start">
          <Plus />{{ t("新增任務", "New task") }}
        </button>
      </div>
      <div class="row">
        <button
          v-for="x in filters"
          :key="x.key"
          :class="{ chosen: filter === x.key }"
          :aria-pressed="filter === x.key"
          @click="filter = x.key"
        >
          {{ x.title }} · {{ x.list.length }}
        </button>
      </div>
      <small v-if="filter === 'mine'">{{
        t("只列出指派給我的未完成任務。", "Only open tasks assigned to me.")
      }}</small>
    </section>
    <form v-if="selected" class="panel col taskForm" @submit.prevent="save">
      <div class="row between">
        <h2>
          {{
            selected.id
              ? t("任務詳情", "Task details")
              : t("新增任務", "New task")
          }}
        </h2>
        <button type="button" @click="selected = undefined">
          {{ t("關閉", "Close") }}
        </button>
      </div>
      <RouterLink
        v-if="selected.project"
        :to="{
          path: '/projects',
          query: { project: selected.project, view: 'tasks' },
        }"
        >{{ selected.project }} →</RouterLink
      >
      <div v-if="waitingOn.length || waitingForMe.length" class="handoffs">
        <div v-for="item in waitingOn" :key="'before' + item.id">
          <strong>{{ t("需先完成", "Waiting for") }}</strong>
          {{ item.title }} · {{ name(item.assignee_id) }} ·
          {{ item.due || t("未排期", "Unscheduled") }}
        </div>
        <div v-for="item in waitingForMe" :key="'after' + item.id">
          <strong>{{ t("完成後可繼續", "Unblocks") }}</strong>
          {{ item.title }} · {{ name(item.assignee_id) }} ·
          {{ item.due || t("未排期", "Unscheduled") }}
        </div>
      </div>
      <label
        >{{ t("任務名稱", "Task title")
        }}<input
          v-model.trim="selected.title"
          required
          maxlength="200"
          :readonly="!s.canEdit"
          name="taskTitle"
      /></label>
      <label
        >{{ labels.detail
        }}<textarea
          v-model="selected.detail"
          rows="2"
          maxlength="5000"
          :readonly="!s.canEdit"
        />
      </label>
      <div class="formGrid">
        <label
          >{{ labels.assignee_id
          }}<select
            v-model="selected.assignee_id"
            :disabled="!s.canEdit"
            aria-label="Task assignee"
          >
            <option
              v-for="m in d.members.filter(
                (v: Data) =>
                  v.role !== 'Viewer' || v.id === selected?.assignee_id,
              )"
              :key="m.id"
              :value="m.id"
            >
              {{ m.name }} · {{ m.role }}
            </option>
          </select></label
        >
        <label
          >{{ labels.due
          }}<input
            v-model="selected.due"
            type="date"
            name="due"
            :disabled="!s.canEdit"
        /></label>
        <label
          >{{ labels.priority
          }}<select v-model="selected.priority" :disabled="!s.canEdit">
            <option v-for="(title, key) in priorities" :key="key" :value="key">
              {{ title }}
            </option>
          </select></label
        >
        <label v-if="!selected.id"
          >{{ t("關聯需求", "Request")
          }}<select v-model="selected.requirement_id" :disabled="!!rid">
            <option value="">{{ t("獨立任務", "Standalone task") }}</option>
            <option v-for="x in items" :key="x.id" :value="x.id">
              {{ numberId(x.number) }} · {{ x.title }}
            </option>
          </select></label
        >
        <label v-else
          >{{ labels.status
          }}<select
            v-model="selected.status"
            :disabled="!canUpdate"
            aria-label="Task status"
          >
            <option v-for="(title, key) in states" :key="key" :value="key">
              {{ title }}
            </option>
          </select></label
        >
      </div>
      <RouterLink
        v-if="selected.id && selected.requirement_id"
        :to="'/requirements/' + selected.requirement_id"
        >{{ numberId(selected.number) }} · {{ selected.requirement }}
        <ArrowUpRight
      /></RouterLink>
      <label v-if="selected.id && canUpdate"
        >{{ t("進度留言", "Progress update")
        }}<textarea
          name="comment"
          v-model="comment"
          rows="2"
          maxlength="3000"
          :placeholder="
            t('記錄進度、受阻原因或下一步', 'Progress, blocker or next action')
          "
        />
      </label>
      <div class="row">
        <button v-if="canUpdate" class="primary">
          {{
            selected.id
              ? t("儲存進度", "Save update")
              : t("建立任務", "Create task")
          }}
        </button>
      </div>
      <small v-if="selected.id && historyError" role="alert">{{
        t(
          "工作紀錄讀取失敗，請重新開啟任務。",
          "Could not load history. Reopen this task.",
        )
      }}</small>
      <template v-if="history.length">
        <h3><Clock3 /> {{ t("工作紀錄", "Activity") }}</h3>
        <article v-for="h in history" :key="h.id" class="event">
          <strong>{{ name(h.author_id) }}</strong> · {{ stamp(h.created_at) }}
          <p v-if="h.comment">{{ h.comment }}</p>
          <p v-for="(v, k) in h.changes" :key="k" class="muted">
            {{ labels[String(k)] }} · {{ display(String(k), v[0]) }} →
            {{ display(String(k), v[1]) }}
          </p>
        </article></template
      >
    </form>
    <p v-else-if="!visible.length" class="answer">
      {{
        d.tasks.length
          ? t(
              "找不到符合的任務，請調整篩選。",
              "No matching tasks. Adjust the filters.",
            )
          : t(
              "還沒有工作紀錄。可以先建立獨立任務，或從需求頁分派工作。",
              "Start with a standalone task or assign work from a request.",
            )
      }}
    </p>
    <div class="workBoard">
      <section
        v-for="(title, k) in states"
        :key="k"
        class="lane"
        :data-stage="k"
      >
        <h3>
          <i />{{ title }} <span>{{ lane(String(k)).length }}</span>
        </h3>
        <button
          v-for="task in lane(String(k))"
          class="workCard"
          :key="task.id"
          @click="open(task)"
        >
          <span class="row between"
            ><small>{{
              [task.project, task.number && numberId(task.number)]
                .filter(Boolean)
                .join(" · ") || t("獨立任務", "Standalone")
            }}</small
            ><span
              class="tag"
              :class="{
                bad: task.priority === 'urgent',
                med: task.priority === 'high',
              }"
              >{{ priorities[task.priority] }}</span
            ></span
          >
          <strong>{{ task.title }}</strong>
          <small v-if="task.waiting_for?.length" class="deadline">{{
            t("等待前置工作", "Waiting for a prerequisite")
          }}</small>
          <span class="memberName">{{ name(task.assignee_id) }}</span>
          <span v-if="task.due" class="row" :class="{ deadline: task.overdue }"
            ><CalendarDays />{{ task.due }}
            {{
              task.overdue
                ? t(
                    "逾期 " + task.overdue + " 天",
                    task.overdue + " days overdue",
                  )
                : ""
            }}</span
          >
        </button>
      </section>
    </div>
    <details class="panel">
      <summary>{{ t("我負責的需求與風險", "My requests and risks") }}</summary>
      <p v-for="i in items.filter((x) => x.mine)" :key="i.id">
        <RouterLink :to="'/requirements/' + i.id"
          >{{ numberId(i.number) }} · {{ i.title }}</RouterLink
        >
        · {{ s.tr(i.status) }} ·
        <RouterLink :to="'/risks?rid=' + i.id"
          >{{ t("檢視風險", "Risks") }} →</RouterLink
        >
      </p>
    </details>
  </template>
</template>
<style scoped>
.workBoard {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 14px;
  align-items: start;
}
.lane {
  background: var(--soft);
  padding: 12px;
  border-radius: 14px;
  min-height: 175px;
  border: 1px solid var(--line);
}
.lane h3 {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 5px 2px;
}
.lane h3 span {
  margin-left: auto;
  color: var(--muted);
}
.lane i {
  height: 9px;
  width: 9px;
  border-radius: 50%;
  background: #8c98b4;
}
.lane[data-stage="doing"] i {
  background: #6862ea;
}
.lane[data-stage="blocked"] i {
  background: #ea7e42;
}
.lane[data-stage="done"] i {
  background: #23a879;
}
.lane .workCard {
  display: grid;
  gap: 12px;
  width: 100%;
  margin-bottom: 10px;
  background: var(--card);
  white-space: normal;
  text-align: left;
  overflow-wrap: anywhere;
  padding: 14px;
  min-width: 0;
  border-radius: 11px;
  box-shadow: 0 2px 5px #20205605;
  justify-content: stretch;
}
.workCard:hover,
.workCard:focus-visible {
  border-color: var(--purple);
}
.workCard strong {
  line-height: 1.6;
}
.workCard span {
  font-size: 12px;
}
.workCard .deadline {
  color: #d4424b;
}
.workCard .memberName {
  color: var(--muted);
}
.workCard svg {
  width: 14px;
}
.event {
  border-top: 1px solid var(--line);
  padding: 12px 0;
  font-size: 13px;
}
@media (max-width: 1150px) {
  .workBoard {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
@media (max-width: 650px) {
  .workBoard {
    grid-template-columns: minmax(0, 1fr);
  }
  .lane {
    min-height: 54px;
  }
}
.handoffs {
  padding: 12px 14px;
  background: #f3f6fb;
  border-radius: 8px;
  overflow-wrap: anywhere;
  line-height: 1.7;
  font-size: 14px;
}
.handoffs strong {
  margin-right: 6px;
  color: #273e7a;
}
</style>
