<script setup lang="ts">
import { computed, ref, onMounted } from "vue";
import { useRoute } from "vue-router";
import {
  ChevronRight,
  ArrowUpRight,
  ClipboardList,
  RefreshCw,
  ListTodo,
  Search,
  ArrowLeft,
} from "lucide-vue-next";
import ProjectPanel from "./ProjectPanel.vue";
import WatchList from "./WatchList.vue";
import Today from "./Today.vue";
import Coordination from "./Coordination.vue";
import { useStore, type Data } from "../store";
import { act, progress, reason, projectLink } from "./brief";
import { label } from "../rc/shared";
const timeline = ref(false);
const s = useStore(),
  { t } = s,
  route = useRoute(),
  tracking = route.path === "/projects";
const data = ref<Data>(),
  name = ref(""),
  risk = ref(route.query.risk === "High" ? "High" : ""),
  loading = ref(false),
  failed = ref(false);
async function load() {
  loading.value = true;
  failed.value = false;
  if (s.ownerLocked) {
    data.value = {
      today: new Date().toISOString().slice(0, 10),
      items: [],
      projects: [],
      completed: 0,
    };
    loading.value = false;
    return;
  }
  try {
    data.value = await s.api("/briefing");
  } catch {
    failed.value = true;
  } finally {
    loading.value = false;
  }
}
onMounted(load);
const items = computed<Data[]>(() => data.value?.items || []),
  projects = computed<Data[]>(() => data.value?.projects || []);
const filtered = computed(() =>
  projects.value.filter(
    (x) =>
      (!risk.value || x.risk === risk.value) &&
      [x.name, ...x.owners, ...x.customers]
        .join(" ")
        .toLowerCase()
        .includes(name.value.trim().toLowerCase()),
  ),
);
const selected = computed(() =>
  projects.value.find((x) => x.name === route.query.project),
);
const detail = computed(() =>
  items.value.filter((x) => x.project === selected.value?.name),
);
const states: Record<string, string[]> = {
  planned: ["規劃中", "Planned"],
  active: ["進行中", "Active"],
  paused: ["暫停", "Paused"],
  closed: ["已結案", "Closed"],
};
</script>
<template>
  <div class="focus">
    <div v-if="failed" class="warn">
      {{ t("無法取得工作資料。", "Could not load work.")
      }}<button @click="load">{{ t("重新載入", "Retry") }}</button>
    </div>
    <div v-else-if="!data" class="empty" role="status">
      {{ t("正在整理工作進度…", "Loading your work…") }}
    </div>
    <Today v-else-if="!tracking" :data="data" />
    <section
      v-else-if="!selected && route.query.project !== undefined"
      class="panel col"
      role="alert"
    >
      <strong>{{
        t(
          "無法開啟這個專案，請確認名稱和工作區。",
          "Project unavailable. Check its name and workspace.",
        )
      }}</strong>
      <RouterLink to="/projects" class="link"
        >{{ t("所有專案", "All projects") }} →</RouterLink
      >
    </section>
    <template v-else-if="selected">
      <RouterLink to="/projects" class="row back"
        ><ArrowLeft />{{ t("所有專案", "All projects") }}</RouterLink
      >
      <div class="pageHead">
        <h1>{{ s.displayName(selected.name) }}</h1>
        <p>
          <template v-if="selected.customers.length"
            >{{ selected.customers.map(s.displayName).join("、") }} ·</template
          >
          {{ selected.owners.join(", ") || t("待指派", "Unassigned") }}
        </p>
      </div>
      <section class="projectDetail panel">
        <ProjectPanel
          :key="selected.project_id"
          :project="selected"
          :items="detail"
          @reload="load"
        />
      </section>
    </template>
    <template v-else>
      <header class="pageHead row between wrap">
        <h1>{{ t("專案追蹤", "Projects") }}</h1>
        <div class="row wrap">
          <button
            :aria-label="t('重新整理', 'Refresh')"
            :disabled="loading"
            @click="load"
          >
            <RefreshCw :class="{ spin: loading }" />
          </button>
          <RouterLink to="/tasks" class="btn"
            ><ListTodo />{{ t("任務看板", "Task board") }}</RouterLink
          >
          <ProjectPanel v-if="s.canEdit" @reload="load" />
        </div>
      </header>
      <Coordination :data="data" />
      <section class="panel projectsPanel">
        <header>
          <h2>
            {{ t("所有專案", "All projects") }}
            <small>{{ filtered.length }}</small>
          </h2>
          <div class="row wrap">
            <button :aria-pressed="!timeline" @click="timeline = false">
              {{ t("清單", "List") }}
            </button>
            <button :aria-pressed="timeline" @click="timeline = true">
              {{ t("時程表", "Timeline") }}
            </button>
            <label class="navSearch"
              ><Search /><input
                type="search"
                v-model="name"
                :placeholder="
                  t('搜尋專案或負責人', 'Project or owner')
                " /></label
            ><select :aria-label="t('風險', 'Risk')" v-model="risk">
              <option value="">{{ t("所有風險", "Any risk") }}</option>
              <option
                v-for="n in ['High', 'Medium', 'Low']"
                :key="n"
                :value="n"
              >
                {{ label(n, s.en) }}
              </option>
            </select>
          </div>
        </header>
        <div v-if="!filtered.length" class="openSpace">
          <ClipboardList /><strong>{{
            projects.length
              ? t("沒有符合的專案", "No matching projects")
              : !s.canEdit
                ? t(
                    "尚無可查看的專案，請聯絡專案負責人。",
                    "No projects to view. Contact the project owner.",
                  )
                : t(
                    "新增需求後，專案會顯示在這裡。",
                    "Add a request to start tracking its project.",
                  )
          }}</strong
          ><RouterLink
            v-if="s.canEdit && !projects.length"
            class="link"
            to="/new"
            >{{ t("新增需求", "New request") }}</RouterLink
          >
        </div>
        <section v-else-if="timeline" class="schedule">
          <article v-for="p in filtered" :key="p.name">
            <RouterLink :to="projectLink(p.name)" @click="timeline = false"
              ><strong>{{ s.displayName(p.name) }}</strong> →</RouterLink
            >
            <p>
              {{ p.start || "—" }}　→　{{
                p.due || t("尚未排定完成日", "Due date unknown")
              }}
            </p>
            <ol>
              <li v-for="(x, i) of p.milestones" :key="i">
                {{ x.due }} · {{ s.displayName(x.title) }} ·
                {{ x.done ? t("已完成", "Done") : t("待完成", "Open") }}
              </li>
              <li
                v-for="x of items
                  .filter((x) => x.project === p.name && x.due)
                  .sort((a, b) => a.due.localeCompare(b.due))"
                :key="x.id"
              >
                <RouterLink :to="x.url"
                  >{{ x.due }} · {{ s.displayName(x.title) }} ·
                  {{ reason(x, s.en) }}</RouterLink
                >
              </li>
            </ol>
          </article>
        </section>
        <div v-else class="projectRows">
          <div class="projectRow labels">
            <span
              v-for="v in [
                t('專案名稱', 'Project'),
                t('負責人', 'Owner'),
                t('預定完成日', 'Target date'),
                t('開發進度', 'Development'),
                t('風險', 'Risk'),
                t('目前狀態', 'Status'),
                t('下一步', 'Next action'),
              ]"
              :key="v"
              >{{ v }}</span
            >
          </div>
          <template v-for="p in filtered" :key="p.name">
            <div class="projectRow" :class="{ chosen: selected === p }">
              <RouterLink
                class="projectName"
                :to="selected === p ? '/projects' : projectLink(p.name)"
                :aria-expanded="selected === p"
                ><ChevronRight /><span
                  >{{ s.displayName(p.name)
                  }}<small v-if="p.customers.length" class="customerLine">{{
                    p.customers.map(s.displayName).join("、")
                  }}</small></span
                ></RouterLink
              >
              <div :data-label="t('負責人', 'Owner')">
                {{ p.owners.join(", ") || t("待指派", "Unassigned") }}
              </div>
              <div
                :data-label="t('預定完成日', 'Next due')"
                :class="{ dangerText: p.late }"
              >
                {{ p.due || "—" }}
              </div>
              <div :data-label="t('開發進度', 'Development')">
                <span v-if="p.units" class="prog"
                  ><progress :value="p.finished" :max="p.units"></progress>
                  {{ progress(p) }}%
                  <small>{{ p.finished }}/{{ p.units }}</small></span
                ><span v-else>{{ t("尚未排程", "Unscheduled") }}</span>
              </div>
              <div :data-label="t('風險', 'Risk')">
                <span :class="['level', p.risk]">{{
                  label(p.risk, s.en)
                }}</span>
              </div>
              <div :data-label="t('目前狀態', 'Status')">
                <span
                  >{{
                    p.waiting
                      ? t("待驗收", "Awaiting acceptance")
                      : states[p.status]?.[+s.en]
                  }}
                </span>
              </div>
              <RouterLink class="actionLink" :to="p.url"
                >{{ act(p.action, s.en) }}<ArrowUpRight
              /></RouterLink>
            </div>
          </template>
        </div>
      </section>
      <WatchList :projects="filtered" />
      <details v-if="projects.length" class="projectFoot">
        <summary>
          {{ t("進度怎麼算？", "How is progress calculated?") }}
        </summary>
        <p class="quiet">
          {{
            t(
              "進度以已完成的 Jira 工單比例計算。未建單的需求改採已分派任務，未排程者不列入分母。",
              "Progress counts completed Jira issues or tasks for requests without an issue. Unscheduled work is excluded.",
            )
          }}
        </p>
      </details>
    </template>
  </div>
</template>
<style scoped>
.schedule {
  padding: 20px;
}
.schedule article {
  border-left: 3px solid var(--purple);
  padding-left: 20px;
  margin-bottom: 20px;
  line-height: 1.8;
  overflow-wrap: anywhere;
}
.schedule li {
  list-style: circle;
  margin-left: 1em;
}
.schedule strong {
  color: var(--purple);
}
</style>

<style>
.projectFoot {
  margin-top: 16px;
}
.projectFoot > summary {
  color: var(--muted);
  padding: 8px 0;
  cursor: pointer;
  font-size: 14px;
}
.projectFoot[open] > summary {
  color: var(--ink);
  font-weight: 600;
}
</style>
