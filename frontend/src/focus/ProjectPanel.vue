<script setup lang="ts">
import BedrockAdvice from "../focus/BedrockAdvice.vue";
import { useRoute } from "vue-router";
import {
  act,
  progress,
  readinessChecks,
  readinessLink,
  releaseLabel,
} from "./brief";
import { computed, ref, onMounted } from "vue";
import { useStore, type Data } from "../store";
import { label } from "../rc/shared";
import Modal from "../Modal.vue";
import DelayImpact from "./DelayImpact.vue";
import Checklist from "./Checklist.vue";
import DecisionDesk from "./DecisionDesk.vue";
import BatchPreview from "./BatchPreview.vue";
import { alertNames } from "./brief";
import { CheckCircle2, CircleAlert } from "lucide-vue-next";
function resolution(check: Data) {
  const dest = readinessLink(check, "");
  if (typeof dest !== "string")
    return check.reason === "no_scope"
      ? t("新增需求", "Add request")
      : t("查看發布計畫", "Review plan");
  const verbs: Record<string, string> = {
    tasks: t("查看任務", "View task"),
    requirements:
      check.key === "development"
        ? t("查看開發進度", "Review progress")
        : t("檢查需求", "Review request"),
    github: t("查看程式變更", "Review changes"),
    ci: t("查看建置結果", "Review build"),
    trace: t("核對交付證據", "Review evidence"),
    tests: t("查看測試案例", "Review tests"),
    sit: t("查看整合測試", "Review integration tests"),
    uat: t("查看驗收紀錄", "Review acceptance"),
    defects: t("查看缺陷", "Review defects"),
  };
  return verbs[dest.split(/[/?]/)[1]] || t("查看詳情", "View details");
}
const props = defineProps<{ project?: Data; items?: Data[] }>(),
  emit = defineEmits(["reload"]),
  s = useStore(),
  { t } = s,
  work = ref<Data>(),
  plan = ref<Data>(),
  task = ref<Data>(),
  forecast = ref<Data>(),
  error = ref(""),
  dep = ref<Data>();
const staff = computed<Data[]>(
  () => work.value?.members.filter((x: Data) => x.role !== "Viewer") || [],
);
const tasks = computed<Data[]>(
  () =>
    work.value?.tasks.filter(
      (x: Data) => x.project_id === props.project?.project_id,
    ) || [],
);
const states: Record<string, string[]> = {
  planned: ["規劃中", "Planned"],
  active: ["執行中", "Active"],
  paused: ["暫停", "Paused"],
  closed: ["結案", "Closed"],
};
const missing = (w: Data) =>
  tasks.value.filter((x) => w.requires.includes(x.id) && x.status !== "done");
const dependencies = computed(() =>
  tasks.value.flatMap((task: Data) =>
    missing(task).map((blocked: Data) => ({ task, blocked })),
  ),
);
async function load() {
  try {
    work.value = await s.api("/tasks");
  } catch {
    error.value = s.error;
  }
}
onMounted(() => {
  if (props.project) load();
});
async function edit() {
  if (!work.value) await load();
  const p = props.project;
  plan.value = {
    project_id: p?.project_id || null,
    name: p?.name || "",
    revision: p?.revision || 0,
    owner_id: p ? p.owner_id : s.me?.id,
    start: p?.start,
    due: p?.due,
    status: p?.status || "planned",
    rollback_confirmed: Boolean(p?.rollback_confirmed),
    milestones: JSON.parse(JSON.stringify(p?.milestones || [])),
  };
}
async function submit(path: string, body: Data, method = "POST") {
  try {
    error.value = "";
    await s.api(path, method, body);
    plan.value = task.value = dep.value = forecast.value = undefined;
    if (props.project) await load();
    emit("reload");
    s.success(t("已更新", "Updated"));
  } catch {
    error.value = s.tr(s.error);
  }
}
function age(time: string) {
  const mins = Math.max(
    0,
    Math.floor((Date.now() - Date.parse(time + "Z")) / 60000),
  );
  return new Intl.RelativeTimeFormat(s.en ? "en" : "zh-TW").format(
    -Math.floor(mins < 60 ? mins : mins < 1440 ? mins / 60 : mins / 1440),
    mins < 60 ? "minute" : mins < 1440 ? "hour" : "day",
  );
}

const route = useRoute();
const tabs = [
  ["overview", "總覽", "Overview"],
  ["tasks", "工作", "Tasks"],
  ["governance", "風險與決策", "Risks & decisions"],
  ["readiness", "發布準備", "Release readiness"],
  ["acceptance", "驗收", "Acceptance"],
];
const extraTabs = [
  ["timeline", "時程", "Timeline"],
  ["delivery", "交付證據", "Delivery evidence"],
];
const allTabs = [...tabs, ...extraTabs];
const tab = computed(
  () => allTabs.find(([key]) => key === route.query.view)?.[0] || "overview",
);
const records = computed(() => props.items?.filter((x) => x.number) || []);
const selection = ref("");
const selected = computed(
  () => records.value.find((x) => x.id === selection.value) || records.value[0],
);
const events = computed(() =>
  [
    ...(props.project?.milestones || []).map((m: Data) => ({
      ...m,
      kind: t("里程碑", "Milestone"),
    })),
    ...tasks.value
      .filter((w) => w.due)
      .map((w) => ({
        ...w,
        kind: t("工作", "Task"),
        done: w.status === "done",
      })),
  ].sort((a, b) => a.due.localeCompare(b.due)),
);
const readiness = computed(() => {
  const gate = props.project?.readiness;
  const checks = readinessChecks(gate, s.en);
  return {
    checks,
    state: gate?.state || "pending",
    open: checks.filter((x) => !x.ready).length,
  };
});
function estimate(w: Data) {
  error.value = "";
  forecast.value = { ...w };
}
function schedule(w: Data) {
  return {
    forecast_due: w.forecast_due || null,
    remaining_days: w.remaining_days === "" ? null : (w.remaining_days ?? null),
  };
}
</script>
<template>
  <section class="projectWork">
    <div
      v-if="project"
      class="workTabs"
      role="tablist"
      :aria-label="t('專案內容', 'Project details')"
    >
      <RouterLink
        v-for="[key, zh, en] in tabs"
        :key="key"
        :to="{ query: { project: project.name, view: key } }"
        role="tab"
        :aria-selected="tab === key"
        >{{ t(zh, en) }}</RouterLink
      >
      <details
        class="projectMoreTabs"
        :open="['timeline', 'delivery'].includes(tab)"
      >
        <summary>{{ t("更多", "More") }}</summary>
        <div>
          <RouterLink
            v-for="[key, zh, en] in extraTabs"
            :key="key"
            role="tab"
            :aria-selected="tab === key"
            :to="{ query: { project: project.name, view: key } }"
            >{{ t(zh, en) }}</RouterLink
          >
        </div>
      </details>
    </div>
    <div class="row wrap">
      <strong v-if="project"
        >{{ states[project.status][+s.en] }} · {{ project.start || "—" }} →
        {{ project.due || "—" }}</strong
      >
      <button v-if="s.canEdit" :class="{ primary: !project }" @click="edit">
        {{
          project ? t("編輯計畫", "Edit plan") : t("建立專案", "New project")
        }}
      </button>
      <button
        v-if="project && s.canEdit && tab === 'tasks'"
        @click="
          task = {
            assignee_id: s.me?.id,
            project_id: project.project_id,
            requirement_id: null,
          }
        "
      >
        {{ t("新增工作", "Add task") }}
      </button>
    </div>
    <p v-if="error && !plan && !task && !dep && !forecast" class="warn">
      {{ error }}
    </p>
    <template v-if="project">
      <p v-if="!(project.owner_id || project.owners?.length)">
        {{
          t(
            "專案負責人待確認，請編輯計畫指派。",
            "Assign an owner in the project plan.",
          )
        }}
      </p>
      <DecisionDesk
        v-if="tab === 'governance'"
        :project="project"
        :staff="staff"
        :today="work?.today"
        @reload="emit('reload')"
      />
      <BedrockAdvice
        v-if="tab === 'overview'"
        :request="{ kind: 'risk', project: project.name }"
        :label="
          t('用 Bedrock 分析專案風險', 'Assess project risks with Bedrock')
        "
      />
      <BedrockAdvice
        v-if="project.delay && ['overview', 'governance'].includes(tab)"
        :request="{ kind: 'delay', project: project.name }"
        :label="t('用 Bedrock 分析交期', 'Assess schedule with Bedrock')"
      />
      <DelayImpact
        v-if="project.delay && ['overview', 'governance'].includes(tab)"
        :data="project.delay"
        :project-id="project.project_id"
        :tasks="tasks"
        @forecast="estimate"
      />
      <template v-if="tab === 'overview'">
        <div class="projectStats">
          <div>
            <small>{{ t("開發完成", "Development") }}</small><b>{{
              project.units
                ? progress(project) + "%"
                : t("尚未排程", "Unscheduled")
            }}</b>
          </div>
          <div>
            <small>{{ t("專案風險", "Risk") }}</small><b>{{
              label(project.risk, s.en)
            }}</b>
          </div>
          <div>
            <small>{{ t("相依性", "Dependency") }}</small><RouterLink
              v-if="dependencies.length"
              :to="{ query: { project: project.name, view: 'tasks' } }"
              >{{ t("有前置工作未完成", "Prerequisite open") }} →</RouterLink
            ><b v-else>{{ t("無已知阻礙", "None known") }}</b>
          </div>
          <div>
            <small>{{ t("通過驗收", "Accepted") }}</small><b
              >{{ project.accepted }} / {{ project.total }}</b
            >
          </div>
          <div>
            <small>{{ t("下一步行動", "Next step") }}</small><RouterLink
              :to="project.url"
              >{{ act(project.action, s.en) }} →</RouterLink
            >
          </div>
        </div>
        <RouterLink
          class="releaseLink"
          :class="readiness.state"
          :to="{ query: { project: project.name, view: 'readiness' } }"
          >{{ t("發布準備", "Release readiness") }} ·
          {{ releaseLabel(readiness.state, s.en) }} →</RouterLink
        >
        <section class="deliveryLine" v-if="project.decision">
          <h3>{{ t("會議決議", "Meeting decision") }}</h3>
          <p>{{ project.decision }}</p>
          <RouterLink
            class="link"
            :to="{ path: '/meetings', query: { project: project.name } }"
            >{{ t("查看會議紀錄", "View notes") }} →</RouterLink
          >
        </section>
        <section class="deliveryLine" v-if="project.change">
          <h3>{{ t("最近的需求變更", "Latest change decision") }}</h3>
          <p>{{ project.change.proposal }} {{ project.change.reason }}</p>
          <RouterLink
            class="link"
            :to="'/requirements/' + project.change.rid + '?details=1'"
            >{{ t("查看決策", "View decision") }} →</RouterLink
          >
        </section>
        <h3>{{ t("專案需求", "Project requests") }}</h3>
        <RouterLink
          class="link"
          v-if="!records.length && s.canEdit"
          :to="{ path: '/new', query: { project: project.name } }"
          >{{ t("新增需求", "New request") }} →</RouterLink
        >
      </template>
      <template v-if="tab === 'timeline'">
        <p v-if="!events.length" class="muted">
          {{ t("尚未安排工作或里程碑", "No dates scheduled") }}
        </p>
        <div
          class="eventLine"
          v-for="w of events"
          :key="w.id || w.due + w.title"
        >
          <time>{{ w.due }}</time><span>{{ w.kind }}</span
          ><strong>{{ w.title }}</strong>
          <span>{{ w.done ? t("已完成", "Done") : t("待完成", "Open") }}</span>
        </div>
      </template>
      <template v-if="tab === 'governance'">
        <div class="governanceGrid">
          <section class="governanceCard">
            <small>{{ t("會議決議", "Meeting decision") }}</small>
            <p v-if="project.decision">{{ project.decision }}</p>
            <p v-else class="muted">
              {{ t("尚未記錄會議決議。", "No meeting decision recorded.") }}
            </p>
            <RouterLink
              class="link"
              :to="{ path: '/meetings', query: { project: project.name } }"
              >{{ t("查看會議紀錄", "View meeting notes") }} →</RouterLink
            >
          </section>
          <section class="governanceCard">
            <small>{{ t("最近變更", "Latest change") }}</small>
            <p v-if="project.change">
              {{ project.change.proposal }} {{ project.change.reason }}
            </p>
            <p v-else class="muted">
              {{ t("目前沒有待處理變更。", "No open change.") }}
            </p>
            <RouterLink
              v-if="project.change"
              class="link"
              :to="'/requirements/' + project.change.rid + '?details=1'"
              >{{ t("查看變更影響", "Review change impact") }} →</RouterLink
            >
          </section>
        </div>
        <h3>{{ t("需要處理的風險", "Risks to address") }}</h3>
        <p
          v-if="
            !project.delay &&
            !records.some((x) => x.alerts?.length || x.risk === 'High')
          "
          class="muted"
        >
          {{ t("目前沒有待處理風險。", "No open risks.") }}
        </p>
        <RouterLink
          v-for="x of records.filter(
            (x) => x.alerts?.length || x.risk === 'High',
          )"
          :key="x.id"
          class="governanceRisk"
          :to="'/risks?rid=' + x.id"
        >
          <span>
            <strong>{{ s.displayName(x.title) }}</strong>
            <small>{{ x.owner || t("待指派", "Unassigned") }}</small>
          </span>
          <span>{{ t("查看處理方式", "Review action") }} →</span>
        </RouterLink>
      </template>
      <template v-if="tab === 'readiness'">
        <BatchPreview
          v-if="records.length > 1"
          :project="project"
          :records="records"
        />
        <section class="readinessSummary" :class="readiness.state">
          <div>
            <small>{{ t("發布準備度", "Release readiness") }}</small>
            <h2>{{ releaseLabel(readiness.state, s.en) }}</h2>
            <p v-if="readiness.open">
              {{
                t(
                  "尚有 " + readiness.open + " 項必要條件未完成",
                  readiness.open === 1
                    ? "1 required check remains open"
                    : readiness.open + " required checks remain open",
                )
              }}
            </p>
            <RouterLink
              v-else-if="readiness.state === 'ready' && records.length"
              :to="'/uat?rid=' + records[0].id"
              >{{
                t("查看驗收與發布紀錄", "Review acceptance and releases")
              }}
              →</RouterLink
            >
          </div>
        </section>
        <div class="readinessList">
          <div
            v-for="check in readiness.checks"
            :key="check.key"
            class="readinessItem"
            :class="check.state"
          >
            <CheckCircle2 v-if="check.ready" />
            <CircleAlert v-else />
            <div>
              <strong>{{ check.label }}</strong>
              <small v-if="check.detail">{{ check.detail }}</small>
              <button
                v-if="
                  s.canEdit &&
                  ['owner', 'rollback'].includes(check.key) &&
                  !check.ready
                "
                class="link"
                @click="edit"
              >
                {{ t("編輯計畫", "Edit plan") }} →
              </button>
              <RouterLink
                v-else-if="
                  !check.ready &&
                  !['owner', 'rollback'].includes(check.key) &&
                  (s.canEdit || check.reason !== 'no_scope')
                "
                class="link"
                :to="readinessLink(check, project.name)"
                >{{ resolution(check) }} →</RouterLink
              >
            </div>
            <span>{{
              check.ready ? t("完成", "Done") : t("待處理", "Open")
            }}</span>
          </div>
        </div>
      </template>
      <template v-if="['overview', 'delivery', 'acceptance'].includes(tab)">
        <p v-if="!records.length">
          {{ t("尚未關聯需求", "No requests linked") }}
        </p>
        <label v-if="tab !== 'overview' && records.length > 1"
          >{{ t("選擇需求", "Select a request")
          }}<select
            :value="selected?.id"
            @change="selection = ($event.target as HTMLSelectElement).value"
          >
            <option v-for="r in records" :key="r.id" :value="r.id">
              {{ s.displayName(r.title) }}
            </option>
          </select></label
        >
        <section
          v-for="x of tab === 'overview' ? records : selected ? [selected] : []"
          :key="x.id"
          class="deliveryLine"
        >
          <div class="row wrap between">
            <RouterLink :to="'/requirements/' + x.id"
              ><strong>{{ s.displayName(x.title) }}</strong> ↗</RouterLink
            ><span>{{ x.owner }} · {{ s.tr(x.status) }}</span>
          </div>
          <p v-for="k in x.alerts" :key="k">{{ alertNames[k]?.[+s.en] }}</p>
          <RouterLink
            v-if="tab === 'overview'"
            class="link"
            :to="'/risks?rid=' + x.id"
            >{{ t("查看風險與處理方式", "Review risks") }} →</RouterLink
          >
          <template v-if="tab === 'delivery'">
            <p v-if="!x.jira">{{ t("尚未建立 Jira 工單", "No Jira issue") }}</p>
            <div class="row wrap" v-if="x.jira">
              <RouterLink :to="'/requirements/' + x.id + '?tab=delivery'"
                >{{ s.issueLabel(x.jira) }} ·
                {{ x.jira_status || "—" }}</RouterLink
              >
              <span>{{
                x.engineer || t("工程負責人待確認", "Unassigned")
              }}</span>
              <template v-if="x.sync_failed"
                ><small>{{
                  t("目前無法取得最新進度", "Latest progress unavailable")
                }}</small>
                <button
                  v-if="s.canEdit"
                  :disabled="!!s.busy"
                  @click="
                    submit('/requirements/' + x.id + '/sync', {
                      issue_id: x.issue_id,
                    })
                  "
                >
                  {{ t("重新同步", "Retry sync") }}
                </button></template
              >
              <small v-else-if="x.synced"
                >{{ t("更新於 ", "Updated ") }}{{ age(x.synced) }}</small
              >
              <button
                v-if="
                  s.canEdit &&
                  s.me?.demo &&
                  x.demo?.startsWith('report-access') &&
                  x.stage !== 'done'
                "
                :disabled="!!s.busy"
                @click="
                  submit('/requirements/' + x.id + '/sync', {
                    issue_id: x.issue_id,
                    scenario: 'done',
                  })
                "
              >
                {{ t("模擬開發完成", "Simulate Done") }}
              </button>
            </div>
            <RouterLink class="link" :to="'/github?rid=' + x.id"
              >GitHub ·
              {{
                x.commits.length
                  ? x.commits.length +
                    " commits · " +
                    x.prs.map((p: number) => "#" + p).join(", ") +
                    " · " +
                    x.ci.join(", ")
                  : t("尚無已確認成果", "No confirmed links")
              }}
              ↗</RouterLink
            >
            <p
              v-for="link in x.development"
              :key="link.repo + link.pr + link.sha"
            >
              <a
                v-if="link.mode === 'Live'"
                :href="
                  'https://github.com/' +
                  link.repo +
                  (link.pr ? '/pull/' + link.pr : '/commit/' + link.sha)
                "
                target="_blank"
                rel="noopener noreferrer"
                >{{ link.repo }} ↗</a
              >
              <span v-else
                >{{ t("模擬資料", "Simulated") }} ·
                {{ s.displayName(link.repo) }}</span
              >
              <span v-if="link.pr">
                · #{{ link.pr }} {{ link.title }} ·
                {{ label(link.state || "—", s.en) }}</span
              >
              · {{ link.sha.slice(0, 8) }}
            </p>
            <div class="projectTools">
              <RouterLink :to="'/requirements/' + x.id + '?tab=delivery'">{{
                t("Jira 交付", "Jira delivery")
              }}</RouterLink><RouterLink :to="'/ci?rid=' + x.id"
                >CI/CD</RouterLink
              >
              <RouterLink :to="'/trace?rid=' + x.id"
                >{{ t("需求追溯", "Traceability") }} · RTM</RouterLink
              >
            </div>
          </template>
          <template v-if="tab === 'acceptance'">
            <div class="projectTools">
              <RouterLink
                v-for="[slug, zh, en] in [
                  ['tests', '測試案例', 'Test cases'],
                  ['sit', '整合測試 · SIT', 'SIT'],
                  ['uat', '使用者驗收 · UAT', 'UAT'],
                  ['defects', '缺陷', 'Defects'],
                ]"
                :key="slug"
                :to="'/' + slug + '?rid=' + x.id"
                >{{ t(zh, en) }}</RouterLink
              >
            </div>
            <Checklist :rid="x.id" />
          </template>
        </section> </template
      ><template v-if="tab === 'tasks'"
        ><p v-if="!tasks.length">
          {{ t("尚未分派工作", "No tasks assigned") }}
        </p>
        <h3>{{ t("工作與相依性", "Tasks and dependencies") }}</h3>
        <section v-for="w in tasks" :key="w.id" class="deliveryLine">
          <div class="row wrap between">
            <RouterLink :to="'/tasks?task=' + w.id">{{ w.title }} ↗</RouterLink>
            <span
              >{{ staff.find((x) => x.id === w.assignee_id)?.name }} ·
              {{ w.due || "—" }} · {{ label(w.status, s.en) }}</span
            >
            <button
              v-if="s.canEdit"
              @click="estimate(w)"
              v-show="w.status !== 'done'"
            >
              {{ t("更新預計完成日", "Update forecast") }} {{ w.forecast_due }}
            </button>
            <button
              v-if="s.canEdit"
              @click="dep = { ...w, requires: [...w.requires] }"
            >
              {{ t("前置工作", "Prerequisites") }} ({{ w.requires.length }})
            </button>
            <button
              v-if="
                w.status !== 'done' &&
                (s.canEdit ||
                  (s.me?.role === 'Engineer' && w.assignee_id === s.me.id))
              "
              :disabled="!!s.busy || !!missing(w).length"
              @click="
                submit(
                  '/tasks/' + w.id,
                  { revision: w.revision, status: 'done' },
                  'PATCH',
                )
              "
            >
              {{ t("標記完成", "Mark complete") }}
            </button>
          </div>
          <p class="dangerText" v-if="missing(w).length">
            {{ t("等待前置工作", "Blocked by") }} ·
            {{
              missing(w)
                .map((x) => x.title)
                .join(", ")
            }}
          </p>
        </section></template
      ></template
    >
    <Modal
      v-if="plan"
      :title="t('專案計畫', 'Project plan')"
      @close="plan = undefined"
      ><form
        class="col"
        @submit.prevent="
          submit('/plans', {
            ...plan,
            start: plan.start || null,
            due: plan.due || null,
          })
        "
      >
        <label
          >{{ t("專案名稱", "Project")
          }}<input
            v-model="plan.name"
            :disabled="!!project"
            required
            maxlength="200"
        /></label>
        <label
          >{{ t("負責人", "Owner")
          }}<select v-model="plan.owner_id">
            <option :value="null">{{ t("待確認", "Unassigned") }}</option>
            <option v-for="u in staff" :key="u.id" :value="u.id">
              {{ u.name }}
            </option>
          </select></label
        >
        <label
          >{{ t("專案狀態", "Status")
          }}<select v-model="plan.status">
            <option v-for="(v, k) in states" :key="k" :value="k">
              {{ v[+s.en] }}
            </option>
          </select></label
        >
        <label>
          <span>
            <input type="checkbox" v-model="plan.rollback_confirmed" />
            {{ t("Rollback 方案已確認", "Rollback plan confirmed") }}
          </span>
        </label>
        <label
          >{{ t("開始日期", "Start date")
          }}<input type="date" v-model="plan.start" /></label
        ><label
          >{{ t("預定完成日", "Due date")
          }}<input type="date" v-model="plan.due" :min="plan.start"
        /></label>
        <div v-for="(m, i) in plan.milestones" :key="i" class="row wrap">
          <input
            aria-label="Milestone"
            v-model="m.title"
            maxlength="200"
            required
          /><input
            aria-label="Target date"
            type="date"
            v-model="m.due"
            required
          /><label
            ><span
              ><input type="checkbox" v-model="m.done" />{{
                t("完成", "Done")
              }}</span
            ></label
          ><button type="button" @click="plan.milestones.splice(i, 1)">
            {{ t("移除", "Remove") }}
          </button>
        </div>
        <button
          type="button"
          @click="
            plan.milestones.push({ title: '', due: plan.due, done: false })
          "
        >
          + {{ t("里程碑", "Milestone") }}
        </button>
        <p v-if="error" class="warn">{{ error }}</p>
        <button class="primary" :disabled="!!s.busy">
          {{ t("儲存計畫", "Save plan") }}
        </button>
      </form></Modal
    >
    <Modal
      v-if="task"
      :title="t('新增工作', 'Add task')"
      @close="task = undefined"
      ><form
        class="col"
        @submit.prevent="
          submit('/tasks', {
            ...task,
            ...schedule(task),
            due: task.due || null,
          })
        "
      >
        <label
          >{{ t("工作名稱", "Task name")
          }}<input v-model="task.title" required maxlength="200"
        /></label>
        <label
          >{{ t("所屬需求", "Request")
          }}<select v-model="task.requirement_id">
            <option :value="null">{{ t("專案工作", "Project task") }}</option>
            <option
              v-for="r in items?.filter((x) => x.number)"
              :key="r.id"
              :value="r.id"
            >
              {{ s.displayName(r.title) }}
            </option>
          </select></label
        >
        <label
          >{{ t("負責人", "Owner")
          }}<select v-model="task.assignee_id">
            <option v-for="u in staff" :key="u.id" :value="u.id">
              {{ u.name }}
            </option>
          </select></label
        >
        <label
          >{{ t("截止日期", "Deadline") }}<input type="date" v-model="task.due"
        /></label>
        <details>
          <summary>{{ t("預估排程（選填）", "Estimate (optional)") }}</summary>
          <label
            >{{ t("預計完成日", "Forecast finish")
            }}<input type="date" v-model="task.forecast_due"
          /></label>
          <label
            >{{ t("剩餘工期（日曆天）", "Remaining calendar days")
            }}<input
              type="number"
              min="0"
              max="3650"
              v-model.number="task.remaining_days"
          /></label>
        </details>
        <p v-if="error" class="warn">{{ error }}</p>
        <button class="primary" :disabled="!!s.busy">
          {{ t("建立工作", "Create task") }}
        </button>
      </form></Modal
    >
    <Modal
      v-if="forecast"
      :title="t('更新預計完成日', 'Update forecast')"
      @close="forecast = undefined"
    >
      <form
        class="col"
        @submit.prevent="
          submit(
            '/tasks/' + forecast.id,
            { revision: forecast.revision, ...schedule(forecast) },
            'PATCH',
          )
        "
      >
        <strong
          >{{ forecast.title }} · {{ t("原訂截止", "Scheduled") }}
          {{ forecast.due || "—" }}</strong
        >
        <label
          >{{ t("預計完成日", "Forecast finish")
          }}<input type="date" v-model="forecast.forecast_due"
        /></label>
        <label
          >{{ t("剩餘工期（日曆天）", "Remaining calendar days")
          }}<input
            type="number"
            min="0"
            max="3650"
            v-model.number="forecast.remaining_days"
        /></label>
        <small>{{
          t(
            "由今天或前置工作完成日中較晚者起算。留空表示未知，0 表示當天可完成。",
            "From today or the last prerequisite, whichever is later. Blank means unknown. Use 0 for same-day work.",
          )
        }}</small>
        <p v-if="error" class="warn">{{ error }}</p>
        <button class="primary" :disabled="!!s.busy">
          {{ t("儲存預估", "Save forecast") }}
        </button>
      </form>
    </Modal>
    <Modal
      v-if="dep"
      :title="t('前置工作', 'Prerequisites')"
      @close="dep = undefined"
      ><form
        class="col"
        @submit.prevent="
          submit(
            '/tasks/' + dep.id + '/dependencies',
            { revision: dep.revision, requires: dep.requires },
            'PUT',
          )
        "
      >
        <label v-for="w in tasks.filter((x) => x.id !== dep?.id)" :key="w.id"
          ><span
            ><input type="checkbox" v-model="dep.requires" :value="w.id" />
            {{ w.title }}</span
          ></label
        >
        <p v-if="tasks.length < 2">
          {{ t("請先新增另一項工作。", "Add another task first.") }}
        </p>
        <p v-if="error" class="warn">{{ error }}</p>
        <button class="primary" :disabled="!!s.busy">
          {{ t("儲存相依性", "Save dependencies") }}
        </button>
      </form></Modal
    >
  </section>
</template>
<style scoped>
.projectWork {
  min-width: 0;
  font-size: 13px;
  line-height: 1.75;
}
.deliveryLine {
  border-top: 1px solid var(--line);
  padding: 14px 0;
  margin-top: 12px;
}
.projectWork button {
  white-space: normal;
}
.projectMoreTabs {
  color: var(--purple);
  font-size: 13px;
  font-weight: 600;
}
.projectMoreTabs summary {
  cursor: pointer;
  list-style: none;
}
.projectMoreTabs summary::-webkit-details-marker {
  display: none;
}
.projectMoreTabs summary::after {
  content: "＋";
  margin-left: 5px;
}
.projectMoreTabs[open] summary::after {
  content: "−";
}
.projectMoreTabs > div {
  display: flex;
  gap: 8px 16px;
  margin-top: 8px;
  padding: 7px 10px;
  border: 1px solid var(--line);
  border-radius: 8px;
  background: var(--soft);
}
.readinessSummary {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 18px;
  --accent: var(--danger);
  border: 1px solid color-mix(in srgb, var(--accent) 35%, var(--line));
  border-radius: 12px;
  background: color-mix(in srgb, var(--accent) 6%, var(--paper));
  padding: 18px;
}
.readinessSummary.ready {
  --accent: var(--positive);
}
.readinessSummary.pending {
  --accent: var(--schedule-warning);
}
.readinessSummary.pending h2,
.readinessItem.pending > svg,
.projectWork .releaseLink.pending {
  color: var(--schedule-warning);
}
.projectWork {
  --schedule-warning: #93600a;
}
:global(.dark .projectWork) {
  --schedule-warning: #ffd47e;
}
.projectWork .releaseLink {
  display: inline-block;
  margin: 12px 0;
  color: var(--danger);
}
.projectWork .releaseLink.ready {
  color: var(--positive);
}
.readinessSummary small,
.readinessSummary p,
.readinessItem small {
  color: var(--muted);
  font-size: 12px;
}
.readinessSummary h2 {
  margin: 4px 0;
  color: var(--danger);
  font-size: 20px;
}
.readinessSummary.ready h2 {
  color: var(--positive);
}
.readinessSummary p {
  line-height: 1.55;
}
.readinessSummary > strong {
  color: var(--fig);
  font-size: 26px;
  white-space: nowrap;
}
.readinessList {
  display: grid;
  gap: 8px;
  margin-top: 16px;
}
.readinessItem {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr) auto;
  align-items: center;
  gap: 10px;
  border: 1px solid var(--line);
  border-radius: 9px;
  padding: 11px 13px;
}
.readinessItem > svg {
  width: 18px;
  height: 18px;
  color: var(--danger);
}
.readinessItem.ready > svg {
  color: var(--positive);
}
.readinessItem strong,
.readinessItem small {
  display: block;
}
.readinessItem span {
  color: var(--muted);
  font-size: 12px;
  white-space: nowrap;
}
.projectWork a {
  font-weight: 600;
  color: var(--purple);
}
</style>
