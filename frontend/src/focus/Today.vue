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
const active = computed<Data[]>(() =>
  data.projects.filter(
    (p: Data) =>
      p.status === "active" || (p.status === "planned" && p.units > p.finished),
  ),
);
const list = computed(() =>
  (filter.value
    ? all.value.filter((x) => x[filter.value])
    : today.value
  ).filter((x) => !mine.value || x.mine),
);
const lead = computed(() => today.value[0]);
const detail = computed(() => {
  const x = lead.value;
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
  if (filter.value && window.innerWidth < 760)
    priorities.value?.scrollIntoView({ block: "start" });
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
          {{ t("AI 今日工作摘要", "AI daily brief")
          }}<small>{{ t("依工作紀錄整理", "From work records") }}</small>
        </h2>
        <p>{{ detail }}</p>
      </div>
      <button @click="open($event, 'ask')">
        {{ t("詢問 AI", "Ask AI") }}<ArrowRight />
      </button>
    </section>
    <div class="workColumns">
      <section ref="priorities" class="workList priorities">
        <header>
          <h2>
            {{
              metrics.find((c) => c.key === filter)?.title ||
              t("今日優先處理事項", "Today’s priorities")
            }}<small>{{ list.length }}</small>
          </h2>
          <label class="row"
            ><input type="checkbox" v-model="mine" />{{
              t("只看我的", "Mine only")
            }}</label
          >
        </header>
        <button v-if="filter" class="ghost link dayBack" @click="filter = ''">
          {{ t("返回今日待辦", "Back to priorities") }}
        </button>
        <div v-if="!list.length" class="openSpace">
          <CheckCircle2 /><strong>{{
            filter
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
              ? t(
                  "建立第一個任務，設定負責人和日期。",
                  "Create your first task and set a deadline.",
                )
              : t("已完成任務 ", "Completed tasks ") + data.completed
          }}</span><RouterLink to="/tasks"
            >{{ t("任務看板", "Task board") }}<ArrowRight
          /></RouterLink>
        </footer>
      </section>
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
            <strong>{{ s.displayName(p.name) }}</strong><span
              v-if="p.risk === 'High'"
              class="riskFlag"
              >{{ t("高風險", "High risk") }}</span
            >
          </div>
          <div>
            <small
              >{{ p.owners.join(", ") || t("待指派", "Unassigned") }} ·
              {{
                p.due?.slice(5).replace("-", "/") || t("未排期", "Unscheduled")
              }}</small
            >
            <span class="miniProg" v-if="p.units"
              ><progress :value="p.finished" :max="p.units" />{{
                progress(p)
              }}%</span
            ><small v-else>{{ t("尚未排程", "Unscheduled") }}</small>
          </div>
        </RouterLink>
      </section>
    </div>
  </div>
</template>
