<script setup lang="ts">
import { computed, ref, onMounted, watch } from "vue";
import { useRoute } from "vue-router";
import {
  Files,
  Clock3,
  CircleCheckBig,
  Layers,
  Plus,
  ChevronDown,
  ArrowRight,
  ArrowUpDown,
  ArrowDown,
  ArrowUp,
  Search,
  ChevronLeft,
  ChevronRight,
  Timer,
  Sparkles,
  ScanText,
  CalendarDays,
  Inbox,
  LoaderCircle,
} from "lucide-vue-next";
import DeliveryGrid from "./DeliveryGrid.vue";
import BriefGrid from "./focus/BriefGrid.vue";
import {
  Columns3,
  RefreshCw,
  LayoutList,
  FileMinus2,
  CircleDashed,
  TriangleAlert,
  FlaskConical,
  CloudOff,
} from "lucide-vue-next";
import Chart from "./Chart.vue";
import Badge from "./Badge.vue";
import {
  useStore,
  numberId,
  initials,
  date,
  statuses,
  priorities,
  type Data,
} from "./store";
const s = useStore(),
  { t } = s,
  dash = useRoute().path === "/analytics";
const management = useRoute().path === "/requirements";
const viewKey = "specflow.req.view." + s.me?.id;
const simple = ref(management && localStorage.getItem(viewKey) !== "delivery");
// 與總覽共用下一步判斷。排序、搜尋及分頁重用同一份工作摘要。
const followUps = ref(new Map<string, Data>());
let version = 0;
async function refreshList() {
  const request = ++version;
  if (s.ownerLocked) {
    rows.value = { items: [], total: 0 };
    followUps.value = new Map();
    return;
  }
  list();
  if (!simple.value) return;
  followUps.value = new Map();
  try {
    const { items }: { items: Data[] } = await s.api("/briefing");
    if (request === version)
      followUps.value = new Map(
        items.filter((x) => x.number).map((x) => [x.id, x]),
      );
  } catch {
    // 共用錯誤列會提示使用者，仍可開啟需求。
  }
}
function toggleView() {
  simple.value = !simple.value;
  localStorage.setItem(viewKey, simple.value ? "simple" : "delivery");
  if (simple.value) quick.value = "all";
  refreshList();
}
const team = ref<Data>();
const d = ref<Data>(),
  rows = ref<Data>(),
  days = ref(30),
  metric = ref("statuses");
const q = ref(""),
  status = ref(""),
  priority = ref(""),
  page = ref(1),
  sort = ref("updated_at"),
  desc = ref(true);
const quick = ref("all");
const grid = ref<InstanceType<typeof DeliveryGrid>>();
const filters = computed(
  () =>
    [
      ["all", t("全部", "All"), LayoutList],
      ["unlinked", t("尚未建單", "Unlinked"), FileMinus2],
      ["progress", t("開發中", "In progress"), CircleDashed],
      ["overdue", t("已逾期", "Overdue"), TriangleAlert],
      ["testing", t("待測試", "Ready for QA"), FlaskConical],
      ["done", t("已完成", "Done"), CircleCheckBig],
      ["error", t("同步異常", "Sync errors"), CloudOff],
    ] as const,
);
const size = dash ? 6 : 12;
let seq = 0,
  timer: number;
async function list() {
  const id = ++seq;
  const params = new URLSearchParams({
    delivery: quick.value,
    brief: String(simple.value),
    q: s.issueSearch(q.value),
    status: status.value,
    priority: priority.value,
    sort: sort.value,
    desc: String(desc.value),
    page: String(page.value),
    size: String(size),
  });
  const res = await s.api("/requirements?" + params);
  if (id === seq) {
    if (page.value > 1 && !res.items.length) {
      page.value = 1;
      await list();
      return;
    }
    rows.value = res;
  }
}
function load() {
  if (s.ownerLocked) {
    rows.value = { items: [], total: 0 };
    return;
  }
  if (dash && !s.me?.demo)
    s.api("/tasks").then((x) => (team.value = x.summary));
  if (dash) s.api("/dashboard").then((x) => (d.value = x));
  refreshList();
}
onMounted(load);
watch([q, status, priority, quick], () => {
  page.value = 1;
  clearTimeout(timer);
  timer = window.setTimeout(list, 180);
});
function order(key: string) {
  desc.value = sort.value === key ? !desc.value : false;
  sort.value = key;
  page.value = 1;
  list();
}
function move(n: number) {
  page.value += n;
  list();
}
const columns = computed(() => ({
  number: t("需求編號", "ID"),
  title: t("需求標題", "Title"),
  customer: t("客戶", "Customer"),
  priority: t("優先順序", "Priority"),
  status: t("狀態", "Status"),
  owner: t("負責人", "Owner"),
  created_at: t("建立日期", "Created"),
  updated_at: t("最後更新", "Updated"),
}));
const cards = computed(() => [
  {
    key: "total",
    name: t("需求總數", "Total requests"),
    icon: Files,
    color: "#6355ee",
    data: d.value?.incoming,
  },
  {
    key: "review",
    name: t("待審核", "Pending review"),
    icon: Clock3,
    color: "#eb9413",
    data: d.value?.sparks[1],
  },
  {
    key: "approved",
    name: t("已核准需求", "Approved requirements"),
    icon: CircleCheckBig,
    color: "#0daf86",
    data: d.value?.completed,
  },
  {
    key: "jira",
    name: t("Jira 已建單", "Jira issues created"),
    icon: Layers,
    color: "#3983f7",
    data: d.value?.delivered,
  },
]);
const palette = [
  "#6658ed",
  "#438bf6",
  "#10b996",
  "#efac3a",
  "#9daac2",
  "#ef718a",
  "#40bacb",
  "#ad75e9",
  "#fc8760",
  "#627397",
];
const groups = computed(() => {
  const data = d.value!;
  const values: Record<string, number> =
    metric.value === "edits"
      ? {
          [t("直接採用", "Unchanged")]: data.edits[0],
          [t("人工修改", "Edited")]: data.edits[1],
        }
      : data[metric.value];
  return Object.entries(values)
    .sort((a, b) => b[1] - a[1])
    .map(([k, value], i) => ({
      name: s.tr(k),
      value,
      itemStyle: { color: palette[i] },
    }));
});
const total = computed(() => groups.value.reduce((a, b) => a + b.value, 0));
const donut = computed(() => ({
  animation: false,
  tooltip: {
    trigger: "item",
    renderMode: "richText",
    formatter: "{b}  {c} ({d}%)",
  },
  series: [
    {
      type: "pie",
      radius: ["68%", "93%"],
      data: groups.value,
      label: { show: false },
      itemStyle: { borderColor: "#fff", borderWidth: 3, borderRadius: 4 },
    },
  ],
}));
const lineNames = computed(() => [
  t("新增需求", "New requests"),
  t("核准需求", "Approvals"),
]);
function series(data: number[], color: string, name = "", small = false) {
  return {
    name,
    type: "line",
    data,
    smooth: 0.37,
    showSymbol: false,
    lineStyle: { width: small ? 1.8 : 2.6 },
    color,
    areaStyle: {
      color: {
        type: "linear",
        x: 0,
        y: 0,
        x2: 0,
        y2: 1,
        colorStops: [
          { offset: 0, color: color + "4a" },
          { offset: 1, color: color + "02" },
        ],
      },
    },
  };
}
function spark(data: number[], color: string) {
  const values = data.reduce((a: number[], v, i) => {
    if (i % 2) a.push(v + data[i - 1]);
    return a;
  }, []);
  return {
    animation: false,
    grid: { top: 3, bottom: 0, left: 1, right: 1 },
    xAxis: { type: "category", show: false, boundaryGap: false },
    yAxis: { show: false, type: "value" },
    series: [series(values, color, "", true)],
  };
}
const line = computed(() => {
  const last = (x: any[]) => x.slice(-days.value);
  const axisLabel = { color: "#8490a7", fontSize: 11, margin: 12 };
  return {
    animation: false,
    tooltip: { trigger: "axis", renderMode: "richText" },
    grid: { left: 30, right: 19, bottom: 28, top: 12 },
    xAxis: {
      type: "category",
      boundaryGap: false,
      data: last(d.value!.dates).map(
        (x) => Number(x.slice(5, 7)) + "/" + Number(x.slice(8)),
      ),
      axisLabel: {
        ...axisLabel,
        interval: days.value === 30 ? 4 : 0,
        hideOverlap: true,
        showMaxLabel: true,
      },
      axisTick: { show: false },
      axisLine: { show: false },
    },
    yAxis: {
      type: "value",
      minInterval: 1,
      axisLabel,
      splitLine: { lineStyle: { type: "dashed", color: "#e5e9f2" } },
    },
    series: [
      series(last(d.value!.incoming), palette[0], lineNames.value[0]),
      series(last(d.value!.completed), palette[2], lineNames.value[1]),
    ],
  };
});
</script>
<template>
  <div class="pageHead row between">
    <div>
      <h1>
        {{
          dash
            ? t("趨勢與統計", "Trends & metrics")
            : $route.path === "/jira"
              ? t("Jira 交付", "Jira delivery")
              : t("需求管理", "Requirements")
        }}
      </h1>
      <p v-if="!management">
        {{
          dash
            ? t(
                "掌握需求進度與團隊交付概況。",
                "Track requirements, reviews and delivery across your workspace.",
              )
            : t(
                "選擇需求，核對客戶期望、待確認事項、風險與驗收方式。",
                "Review goals, open questions, risks and acceptance criteria.",
              )
        }}
      </p>
    </div>
    <RouterLink v-if="s.canEdit" class="btn primary" to="/new"
      ><Plus />{{ t("新增需求", "New request") }}</RouterLink
    >
  </div>
  <div v-if="s.error" class="panel pad">
    <button @click="load">{{ t("重新載入", "Reload") }}</button>
  </div>
  <details v-if="dash" class="secondaryViews">
    <summary>{{ t("更多工作視圖", "More workspace views") }}</summary>
    <div class="jump row wrap">
      <RouterLink to="/tasks"
        >{{ t("任務與進度", "Tasks & progress") }} →</RouterLink
      >
      <RouterLink to="/reports">{{
        t("管理報表", "Executive reports")
      }}</RouterLink><RouterLink to="/trace">{{
        t("追溯矩陣", "Traceability")
      }}</RouterLink>
      <RouterLink to="/risks">{{
        t("風險中心", "Risk center")
      }}</RouterLink><RouterLink to="/copilot">{{
        t("專案助手", "AI Copilot")
      }}</RouterLink>
    </div>
  </details>
  <section v-if="dash && team && !s.me?.demo" class="panel teamPulse">
    <div>
      <h2>{{ t("團隊工作", "Team work") }}</h2>
      <p class="muted">
        {{
          team.active || team.done
            ? t("依負責人與截止日追蹤", "Track work by assignee and due date")
            : t(
                "從新增需求或建立第一個任務開始。",
                "Start with a request or your first task.",
              )
        }}
      </p>
    </div>
    <div class="row wrap">
      <RouterLink
        v-for="[k, cn, en] in [
          ['mine', '我的待辦', 'My open tasks'],
          ['overdue', '逾期', 'Overdue'],
          ['blocked', '受阻', 'Blocked'],
          ['done', '已完成', 'Done'],
        ]"
        :key="k"
        :to="'/tasks?view=' + k"
        ><strong>{{ team[k] }}</strong
        >{{ t(cn, en) }}</RouterLink
      >
    </div>
    <RouterLink to="/tasks" class="btn"
      >{{ t("開啟任務看板", "Open board") }} →</RouterLink
    >
  </section>
  <template v-if="dash && d && (d.total || s.me?.demo)">
    <div class="stats">
      <div
        v-for="c in cards"
        :key="c.key"
        class="panel stat"
        :style="{ '--tone': c.color }"
      >
        <div class="row">
          <i><component :is="c.icon" /></i>{{ c.name }}
        </div>
        <div class="row between">
          <strong>{{ d[c.key] }}</strong><Chart
            class="spark"
            :option="spark(c.data, c.color)"
            :title="t('近 30 天，每兩日加總', '30 days, grouped in pairs')"
          />
        </div>
      </div>
    </div>
    <div class="plots">
      <div class="panel plot">
        <header class="row between">
          <h2>{{ t("需求趨勢", "Request trends") }}</h2>
          <div class="picker">
            <CalendarDays /><select v-model="days" aria-label="Period">
              <option :value="30">{{ t("最近 30 天", "Last 30 days") }}</option>
              <option :value="7">
                {{ t("最近 7 天", "Last 7 days") }}
              </option></select
            ><ChevronDown />
          </div>
        </header>
        <div class="row legends">
          <span v-for="(n, i) in lineNames" :key="i"
            ><i :style="{ background: palette[i * 2] }" />{{ n }}</span
          >
        </div>
        <Chart class="line" :option="line" />
      </div>
      <div class="panel plot">
        <header class="row between">
          <h2>
            {{
              metric === "statuses"
                ? t("需求狀態分布", "Request status")
                : metric === "priorities"
                  ? t("優先順序分布", "Priority mix")
                  : t("人工修改比例", "Human edits")
            }}
          </h2>
          <div class="picker">
            <select v-model="metric" aria-label="Distribution">
              <option value="statuses">{{ t("狀態", "Status") }}</option>
              <option value="priorities">
                {{ t("優先順序", "Priority") }}
              </option>
              <option value="edits">
                {{ t("AI 草稿", "AI drafts") }}
              </option></select
            ><ChevronDown />
          </div>
        </header>
        <div v-if="total" class="distribution">
          <div class="donutRing">
            <Chart :option="donut" />
            <div>
              <strong>{{ total }}</strong>{{
                metric === "edits"
                  ? t("核准次數", "Approvals")
                  : t("需求總數", "Requests")
              }}
            </div>
          </div>
          <div class="key">
            <div v-for="g in groups" :key="g.name">
              <i :style="{ background: g.itemStyle.color }" /><span>{{
                g.name
              }}</span
              ><b>{{ g.value }}</b
              ><small>{{ Math.round((100 * g.value) / total) }}%</small>
            </div>
          </div>
        </div>
        <div v-else class="empty">{{ t("尚無資料", "No data") }}</div>
      </div>
    </div>
    <div class="panel secondary">
      <div>
        <ScanText />{{ t("待分析", "Pending analysis") }}<b>{{ d.pending }}</b>
      </div>
      <div>
        <Timer />{{ t("平均審核時間", "Avg. review time")
        }}<b>{{
          d.hours === null ? "—" : d.hours + (s.en ? " h" : " 小時")
        }}</b>
      </div>
      <div>
        <Sparkles />{{ t("AI 草稿直接採用率", "AI draft adoption")
        }}<b>{{ d.adoption === null ? "—" : d.adoption + "%" }}</b>
      </div>
    </div>
  </template>
  <div v-if="rows" class="panel tablebox" :class="{ deliveryTable: !dash }">
    <header class="row between">
      <h2>
        {{
          dash
            ? t("最近需求", "Recent requests")
            : t("所有需求", "All requests")
        }}
        <small v-if="!dash">{{ rows.total }}</small>
      </h2>
      <RouterLink v-if="dash" class="link row" to="/requirements"
        >{{ t("查看全部", "View all") }}<ArrowRight
      /></RouterLink>
      <div v-else class="row">
        <button
          class="ghost"
          :aria-label="t('重新整理清單', 'Refresh list')"
          :title="t('重新整理清單', 'Refresh list')"
          :disabled="!!s.busy"
          @click="refreshList"
        >
          <RefreshCw :class="{ spin: s.busy }" />
        </button>
        <button v-if="management" @click="toggleView">
          {{
            simple
              ? t("交付詳情", "Delivery view")
              : t("需求摘要", "Request summaries")
          }}
        </button>
        <button
          v-if="!simple"
          @click="grid && (grid.customize = true)"
          aria-label="Columns"
        >
          <Columns3 />{{ t("顯示欄位", "Columns") }}
        </button>
      </div>
    </header>
    <div
      v-if="!dash && !simple"
      class="quickFilters"
      role="group"
      :aria-label="t('快速篩選', 'Quick filters')"
    >
      <button
        v-for="[k, n, icon] in filters"
        :key="k"
        :aria-pressed="quick === k"
        @click="quick = k"
      >
        <component :is="icon" />{{ n }}
      </button>
    </div>
    <div class="filters row">
      <div class="search">
        <Search /><input
          v-model="q"
          :aria-label="
            dash
              ? t('搜尋需求', 'Search requests')
              : t(
                  '搜尋需求、工單或負責人',
                  'Search requests, issues or assignees',
                )
          "
          type="search"
          :placeholder="
            !dash
              ? t(
                  '搜尋需求、Jira 工單或負責人',
                  'Search requests, issues or assignees',
                )
              : t(
                  '搜尋編號、標題、客戶或負責人',
                  'Search ID, title, customer or owner',
                )
          "
        />
      </div>
      <div class="picker">
        <select v-model="status" aria-label="Status">
          <option value="">{{ t("所有狀態", "All statuses") }}</option>
          <option v-for="x in statuses" :key="x" :value="x">
            {{ s.tr(x) }}
          </option></select
        ><ChevronDown />
      </div>
      <div class="picker">
        <select v-model="priority" aria-label="Priority">
          <option value="">{{ t("所有優先順序", "All priorities") }}</option>
          <option v-for="x in priorities" :key="x" :value="x">
            {{ s.tr(x) }}
          </option></select
        ><ChevronDown />
      </div>
    </div>
    <BriefGrid
      v-if="simple"
      :items="rows.items"
      :follow-ups="followUps"
      @order="order"
    />
    <DeliveryGrid
      v-else-if="!dash"
      ref="grid"
      :items="rows.items"
      :sort="sort"
      :desc="desc"
      @order="order"
      @refresh="list"
    />
    <div v-else class="overflow-x-auto">
      <table>
        <thead>
          <tr>
            <th v-for="(label, k) in columns" :key="k">
              <button @click="order(k)">
                {{ label
                }}<component
                  :is="sort !== k ? ArrowUpDown : desc ? ArrowDown : ArrowUp"
                />
              </button>
            </th>
          </tr>
        </thead>
        <tbody>
          <tr
            v-for="r in rows.items"
            :key="r.id"
            @click="$router.push('/requirements/' + r.id)"
          >
            <td>
              <RouterLink class="link" :to="'/requirements/' + r.id">{{
                numberId(r.number)
              }}</RouterLink>
            </td>
            <td class="titleCell">{{ r.title }}</td>
            <td>{{ r.customer }}</td>
            <td><Badge :value="r.priority" /></td>
            <td><Badge :value="r.status" /></td>
            <td>
              <div class="row">
                <i class="avatar" :class="{ peach: r.owner[0] === 'O' }">{{
                  initials(r.owner)
                }}</i>{{ r.owner }}
              </div>
            </td>
            <td>{{ date(r.created_at) }}</td>
            <td>{{ date(r.updated_at) }}</td>
          </tr>
        </tbody>
      </table>
    </div>
    <div v-if="!rows.total" class="empty">
      <Inbox />{{ t("找不到符合的需求", "No matching requests") }}
    </div>
    <footer class="row between">
      <span
        >{{
          rows.total
            ? (page - 1) * size + 1 + "–" + Math.min(page * size, rows.total)
            : 0
        }}
        / {{ rows.total }}</span
      >
      <div class="row">
        <button aria-label="Previous" :disabled="page === 1" @click="move(-1)">
          <ChevronLeft /></button
        >{{ page
        }}<button
          aria-label="Next"
          :disabled="page * size >= rows.total"
          @click="move(1)"
        >
          <ChevronRight />
        </button>
      </div>
    </footer>
  </div>
  <div v-else-if="s.busy" class="empty"><LoaderCircle class="spin" /></div>
</template>
