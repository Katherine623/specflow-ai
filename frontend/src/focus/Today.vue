<script setup lang="ts">
import { computed, ref, watch, nextTick } from "vue";
import {
  Plus,
  ArrowUpRight,
  ArrowRight,
  ChevronRight,
  Clock3,
  MessageSquareText,
  Layers3,
  ClipboardCheck,
  FileText,
  Sparkles,
  CheckCircle2,
} from "lucide-vue-next";
import { useStore, type Data } from "../store";
import { act, reason, focusItems, progress, projectLink } from "./brief";
import Coordination from "./Coordination.vue";
import HubDigest from "../hub/HubDigest.vue";
const { data } = defineProps<{ data: Data }>();
const s = useStore(),
  { t } = s;
const filter = ref(""),
  mine = ref(false),
  limit = ref(6),
  priorities = ref<HTMLElement>();
const metrics = computed(() =>
  [
    { key: "late", title: t("已逾期", "Overdue"), icon: Clock3 },
    {
      key: "confirm",
      title: t("待確認", "Needs review"),
      icon: MessageSquareText,
    },
    { key: "progress", title: t("開發中", "In development"), icon: Layers3 },
    {
      key: "accept",
      title: t("待驗收", "Awaiting acceptance"),
      icon: ClipboardCheck,
    },
  ].map((c) => ({
    ...c,
    count: data.items.filter((x: Data) => x[c.key]).length,
  })),
);
const greeting = computed(() => {
  const hour = new Date().getHours();
  const name = s.me?.name?.split(" ")[0] || "";
  return (
    (hour < 12
      ? t("早安", "Good morning")
      : hour < 18
        ? t("午安", "Good afternoon")
        : t("晚安", "Good evening")) +
    t("，", ", ") +
    name
  );
});
const day = computed(() =>
  new Intl.DateTimeFormat(s.en ? "en-US" : "zh-TW", {
    year: "numeric",
    month: "long",
    day: "numeric",
    weekday: "long",
  }).format(new Date(data.today + "T12:00:00")),
);
const all = computed<Data[]>(() => data.items);
const today = computed(() => focusItems(all.value));
const queue = computed(() =>
  filter.value ? all.value.filter((x) => x[filter.value]) : today.value,
);
const mineCount = computed(() => queue.value.filter((x) => x.mine).length);
const active = computed<Data[]>(() =>
  data.projects.filter(
    (p: Data) =>
      p.status === "active" || (p.status === "planned" && p.units > p.finished),
  ),
);
const list = computed(() => queue.value.filter((x) => !mine.value || x.mine));
const urgentDecision = computed(() => {
  const d = data.decisions?.[0];
  return d && (d.due <= data.today || !today.value.length) ? d : undefined;
});
const lead = computed(() => today.value[0]);
const detail = computed(() => {
  if (!data.projects?.length && !all.value.length && !data.completed)
    return s.canEdit
      ? t(
          "先新增一筆客戶需求，或建立專案安排工作。",
          "Add a customer request or create a project to schedule work.",
        )
      : t(
          "目前沒有可查看的工作。請向專案負責人確認工作區。",
          "No work to view. Check the workspace with your project owner.",
        );
  const decision = urgentDecision.value;
  if (decision)
    return t(
      `請${decision.mine ? "" : "和 " + decision.owner + " "}確認「${decision.question}」，期限 ${decision.due}。逾期影響 · ${decision.impact}`,
      `${decision.mine ? "Decide" : "Check with " + decision.owner} · ${decision.question} · due ${decision.due}. Impact of delay · ${decision.impact}`,
    );
  const x = lead.value;
  if (!x && data.overlaps?.length)
    return t(
      "請和 " + data.overlaps[0].owner + " 確認跨專案工作順序。",
      "Confirm cross-project priorities with " + data.overlaps[0].owner + ".",
    );
  if (!x)
    return t(
      "目前沒有急件。可從進行中的專案檢查下一個里程碑。",
      "No urgent items. Check upcoming project milestones.",
    );
  const target = x.next_task || s.displayName(x.title);
  let text =
    t("先和 ", "Start with ") +
    (x.owner || t("負責人", "the owner")) +
    t(" 確認「", " on “") +
    target +
    t("」", "”");
  if (x.late)
    text += t(
      "的新交期，避免影響後續工作。",
      ". Agree on a new deadline to unblock delivery.",
    );
  else text += t("，", " · ") + reason(x, s.en) + t("。", ".");
  const second = today.value.find(
    (v) => v.id !== x.id && (v.today || v.accept || v.confirm),
  );
  if (second)
    text +=
      " " +
      (second.today ? t("今天到期", "Due today") : act(second.action, s.en)) +
      t("的項目是「", " · “") +
      (second.next_task || s.displayName(second.title)) +
      t("」。", "”.");
  return text;
});
watch([filter, mine], () => (limit.value = 6));
async function select(key: string) {
  filter.value = filter.value === key ? "" : key;
  mine.value = false;
  await nextTick();
  if (!priorities.value || !filter.value) return;
  const y = priorities.value.getBoundingClientRect().top;
  if (y < 84 || y + 175 > window.innerHeight)
    priorities.value.scrollIntoView({ block: "start" });
}
function due(x: Data) {
  if (x.late)
    return (
      t("逾期 ", "") +
      Math.round((Date.parse(data.today) - Date.parse(x.due)) / 86400000) +
      t(" 天", "d overdue")
    );
  if (x.today) return t("今天到期", "Due today");
  return x.due?.slice(5).replace("-", "/") || t("待安排", "To schedule");
}
function open(e: MouseEvent, name: string) {
  (e.currentTarget as HTMLElement).dispatchEvent(
    new CustomEvent(name, { bubbles: true }),
  );
}
</script>
<template>
  <div class="workday">
    <header class="dayHead">
      <div>
        <h1>{{ greeting }}</h1>
        <p>{{ day }}</p>
      </div>
      <div class="dayOps">
        <RouterLink v-if="s.me?.slug === 'workday'" class="btn" to="/advanced"
          >{{ t("所有功能", "All tools") }}<ArrowUpRight
        /></RouterLink>
        <button @click="open($event, 'weekly')">
          <FileText />{{ t("產生週報", "Weekly report") }}
        </button>
        <RouterLink v-if="s.canEdit" class="btn primary" to="/new"
          ><Plus />{{ t("新增需求", "New request") }}</RouterLink
        >
      </div>
    </header>
    <section
      class="focusCounts dayMetrics"
      :aria-label="t('工作指標', 'Work indicators')"
    >
      <button
        v-for="c in metrics"
        :key="c.key"
        :class="c.key"
        :aria-pressed="filter === c.key"
        @click="select(c.key)"
      >
        <span class="mi"><component :is="c.icon" /></span>
        <span class="mText"
          >{{ c.title }}<b>{{ c.count }}</b></span
        ><ArrowUpRight />
      </button>
    </section>
    <section class="digest">
      <span class="digestIcon"><Sparkles /></span>
      <div>
        <h2>
          {{ t("今日重點", "Today’s focus") }}
        </h2>
        <p>{{ detail }}</p>
      </div>
      <RouterLink
        class="btn nextAction"
        v-if="urgentDecision"
        :to="{
          path: '/projects',
          query: {
            project: urgentDecision.project,
            view: 'governance',
            decision: urgentDecision.id,
          },
        }"
      >
        {{
          urgentDecision.mine
            ? t("處理決策", "Review decision")
            : t("查看決策", "View decision")
        }}<ArrowRight />
      </RouterLink>
      <RouterLink v-else-if="lead?.url" class="btn nextAction" :to="lead.url">
        {{ act(lead.action, s.en) }}<ArrowRight />
      </RouterLink>
      <button v-else @click="open($event, 'ask')">
        {{ t("問助手", "Ask assistant") }}<ArrowRight />
      </button>
    </section>
    <div v-if="s.me?.slug === 'workday'" class="dayShortcuts">
      <RouterLink to="/tasks">{{
        t("任務與相依", "Tasks and dependencies")
      }}</RouterLink>
      <RouterLink to="/risks">{{ t("風險中心", "Risk center") }}</RouterLink>
      <RouterLink to="/trace">{{
        t("交付證據", "Delivery evidence")
      }}</RouterLink>
      <RouterLink to="/defects">{{
        t("處理缺陷", "Review defects")
      }}</RouterLink>
      <RouterLink to="/uat">{{
        t("驗收與發布", "Acceptance and release")
      }}</RouterLink>
    </div>
    <Coordination v-if="s.me?.slug === 'workday'" :data="data" />
    <div class="workColumns">
      <section ref="priorities" class="workList priorities">
        <header>
          <h2>
            {{
              metrics.find((c) => c.key === filter)?.title ||
              t("今天要處理的事", "Today’s work")
            }}<small>{{ list.length }}</small>
          </h2>
          <div class="queueControls">
            <button
              class="queueMine"
              :aria-pressed="mine"
              @click="mine = !mine"
            >
              {{ t("我負責或參與", "My work") }}<b>{{ mineCount }}</b>
            </button>
          </div>
        </header>
        <div v-if="mine" class="scopeNote">
          <span>{{
            t(
              "包含我負責的需求，或有任務指派給我的項目。",
              "Requests I own or items with tasks assigned to me.",
            )
          }}</span>
          <RouterLink to="/tasks?view=mine"
            >{{ t("只看指派給我的未完成任務", "My open tasks") }} →</RouterLink
          >
        </div>
        <button v-if="filter" class="ghost link dayBack" @click="filter = ''">
          {{ t("返回今日待辦", "Back to priorities") }}
        </button>
        <div v-if="!list.length" class="openSpace">
          <CheckCircle2 /><strong>{{
            mine
              ? t(
                  "這份清單沒有你負責或參與的項目",
                  "No items you own or participate in here",
                )
              : filter
                ? t("目前沒有符合條件的項目", "No matching items")
                : t("目前沒有待辦事項", "Nothing pending")
          }}</strong>
        </div>
        <RouterLink
          v-for="x of list.slice(0, limit)"
          :key="x.id"
          :to="x.url"
          class="dayItem"
        >
          <span
            :class="[
              'dayMark',
              x.late
                ? 'hot'
                : x.accept
                  ? 'ready'
                  : x.confirm
                    ? 'ask'
                    : 'active',
            ]"
          ></span>
          <div>
            <strong>{{ x.next_task || s.displayName(x.title) }}</strong><small
              >{{
                s.displayName(x.project) || t("獨立工作", "Standalone task")
              }}
              · {{ x.owner || t("待指派", "Unassigned") }}</small
            >
          </div>
          <div class="dayEnd">
            <b :class="{ dangerText: x.late }">{{ due(x) }}</b><small>{{
              act(x.action, s.en)
            }}</small>
          </div>
          <ChevronRight />
        </RouterLink>
        <button
          v-if="list.length > limit"
          class="ghost link dayBack"
          @click="limit += 6"
        >
          {{ t("顯示更多", "Show more") }} ({{ list.length - limit }})
        </button>
        <footer class="teamPulse">
          <span>{{
            !all.length && !data.completed
              ? !s.canEdit
                ? t("尚無任務", "No tasks yet")
                : t(
                    "建立第一個任務，設定負責人和日期。",
                    "Create your first task and set a deadline.",
                  )
              : t("已完成任務 ", "Completed tasks ") + data.completed
          }}</span><RouterLink to="/tasks"
            >{{ t("任務看板", "Task board") }}<ArrowRight
          /></RouterLink>
        </footer>
      </section>
      <div class="dayAside">
        <section class="workList activeList">
          <header>
            <h2>{{ t("進行中的專案", "Active projects") }}</h2>
            <RouterLink to="/projects"
              >{{ t("查看全部", "View all") }}<ChevronRight
            /></RouterLink>
          </header>
          <div v-if="!active.length" class="openSpace">
            {{ t("尚無進行中的專案", "No active projects") }}
          </div>
          <RouterLink
            v-for="p of active.slice(0, 5)"
            :key="p.project_id"
            :to="projectLink(p.name)"
            class="dayProject"
          >
            <div>
              <strong>{{ s.displayName(p.name) }}</strong>
              <span v-if="p.waiting" class="pendingBadge">{{
                t("待驗收", "Awaiting acceptance")
              }}</span>
              <span v-if="p.risk === 'High'" class="riskFlag">{{
                t("高風險", "High risk")
              }}</span>
            </div>
            <div>
              <small
                >{{ p.owners.join(", ") || t("待指派", "Unassigned") }} ·
                {{
                  p.due?.slice(5).replace("-", "/") ||
                  t("未排期", "Unscheduled")
                }}</small
              >
              <span class="miniProg" v-if="p.units"
                ><progress :value="p.finished" :max="p.units" /><template
                  v-if="p.waiting"
                  >{{ t("開發", "Dev ") }}</template
                >{{ progress(p) }}%</span
              ><small v-else>{{ t("尚未排程", "Unscheduled") }}</small>
            </div>
          </RouterLink>
        </section>
        <HubDigest />
      </div>
    </div>
  </div>
</template>

<style scoped>
.dayAside {
  display: grid;
  gap: 22px;
  align-content: start;
  min-width: 0;
}
.scopeNote {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
  padding: 10px 20px;
  font-size: 13px;
  border-bottom: 1px solid var(--line);
}
.scopeNote a {
  font-weight: 600;
}
.workColumns {
  margin-bottom: 22px;
}
.priorities {
  scroll-margin-top: 92px;
}
.digest .nextAction {
  background: var(--paper);
  border: 1px solid var(--line);
  margin-left: auto;
  color: var(--purple);
  white-space: nowrap;
  flex-shrink: 0;
}
@media (max-width: 760px) {
  .digest .nextAction {
    margin: 0;
  }
}
.pendingBadge {
  display: inline-block;
  color: #185890;
  background: #e8f3ff;
  border-radius: 5px;
  font-size: 12px;
  padding: 3px 6px;
  white-space: nowrap;
}
</style>

<style scoped>
.dayShortcuts {
  display: flex;
  flex-wrap: wrap;
  gap: 10px 22px;
  font-size: 14px;
  color: #174e98;
}
.dayShortcuts a:hover {
  text-decoration: underline;
}
</style>
