<script setup lang="ts">
import { useRouter } from "vue-router";
import { computed, defineAsyncComponent, ref } from "vue";
import { useStore, numberId, type Data } from "../store";
import { useRc, label, gapLabel, download, pct } from "./shared";
import Grid from "./Grid.vue";
const Chart = defineAsyncComponent(() => import("../Chart.vue"));
import { ArrowUpRight, PlayCircle } from "lucide-vue-next";
const s = useStore(),
  { t } = s,
  { data: d, run, page, items, query, url, appliedUrl, fetchData } = useRc();
const router = useRouter();
const showMore = ref(false);
const headline = ["requirements", "high", "defects", "uat"];
const healthText: Record<string, string> = {
  Critical: "高風險",
  Watch: "需關注",
  Stable: "穩定",
};
const pendingFilters = computed(() => url.value !== appliedUrl.value);
async function showcase(copy = false) {
  const r = await run(
    "/showcase" + (copy ? "?copy_id=" + crypto.randomUUID() : ""),
  );
  if (r?.id) await router.push("/requirements/" + r.id);
}
const types = [
  ["executive", "管理摘要", "Executive summary"],
  ["weekly", "每週進度", "Weekly report"],
  ["risk", "風險報告", "Risk report"],
  ["delivery", "交付報告", "Delivery report"],
  ["uat", "驗收報告", "UAT report"],
  ["impact", "變更影響", "Change impact"],
];
const names: Record<string, string> = {
  delegate: "Seven-day delegated report access",
  reports: "Department reports",
  sso: "Single sign-on",
  salesforce: "CRM sync",
  languages: "Localization",
  refund: "Refunds",
  api: "API revision",
  scope: "Scope change",
  failure: "Failing CI",
  uat: "Done without UAT",
  conflict: "Conflicting specifications",
};
const chosen = ref(sessionStorage.rcScenario || "delegate");
const scenario = computed(() =>
  items.value.find((x) => x.demo === chosen.value),
);
async function load(code: string, copy = false) {
  const id = copy ? crypto.randomUUID() : "";
  const result = await run("/demo/" + code + (id ? "?copy_id=" + id : ""));
  if (result?.id) {
    chosen.value = code + (id ? "-" + id : "");
    sessionStorage.rcScenario = chosen.value;
  }
}
// AI 評估：API 的指標鍵名不變，畫面一律顯示中英文標籤。
const metricNames: Record<string, [string, string]> = {
  Samples: ["評估筆數", "Cases"],
  Precision: ["精確率", "Precision"],
  Recall: ["召回率", "Recall"],
  F1: ["F1", "F1"],
  UnsupportedClaimRate: ["無依據比例", "Unsupported claims"],
  CitationAccuracy: ["引用正確率", "Citation accuracy"],
  Coverage: ["涵蓋率", "Coverage"],
  LatencyMs: ["延遲（ms）", "Latency (ms)"],
  TokenUsage: ["Token 用量", "Token usage"],
  CostPerRequest: ["每次成本", "Cost per request"],
  HumanEditRate: ["人工修改率", "Human edit rate"],
};
const rateMetrics = [
  "Precision",
  "Recall",
  "F1",
  "UnsupportedClaimRate",
  "CitationAccuracy",
  "Coverage",
  "HumanEditRate",
];
const evaluationGroups: Record<string, [string, string]> = {
  analysis: ["需求分析", "Requirement analysis"],
  conflict: ["規格衝突", "Specification conflicts"],
  missing: ["資訊缺口", "Missing information"],
  impact: ["影響分析", "Impact analysis"],
  cases: ["測試案例", "Test cases"],
};
function metricLabel(key: string) {
  const name = metricNames[key];
  return name ? t(name[0], name[1]) : key.replace(/([a-z])([A-Z])/g, "$1 $2");
}
function metricValue(key: string, value: unknown) {
  if (value === null || value === undefined)
    return t("尚未評估", "Not measured");
  if (typeof value === "number" && rateMetrics.includes(key))
    return Math.round(value * 1000) / 10 + "%";
  return String(value);
}
const groupLabel = (key: string) => {
  const name = evaluationGroups[key];
  return name ? t(name[0], name[1]) : key;
};
const format = (k: string, v: any) =>
  k === "health" && !s.en && v
    ? healthText[v] || v
    : [
          "delivery",
          "overdue",
          "build",
          "coverage",
          "uat",
          "scopeChanges",
          "aiAdoption",
        ].includes(k)
      ? pct(v)
      : (v ?? "N/A");
const trend = computed(() => ({
  tooltip: { trigger: "axis" as const },
  grid: { left: 40, right: 20, top: 42, bottom: 28 },
  legend: { textStyle: { color: "#8a96ae" } },
  xAxis: {
    type: "category" as const,
    data: d.value.trend.map((x: Data) => x.date.slice(5)),
  },
  yAxis: { type: "value" as const, minInterval: 1 },
  series: [
    ["count", "需求變動", "Changes", "#6254e9"],
    ["previous", "前期", "Prior period", "#94abc8"],
    ["defects", "新增缺陷", "Defects", "#eb7066"],
  ].map(([k, cn, en, color]) => ({
    name: t(cn, en),
    type: "line" as const,
    color,
    data: d.value.trend.map((x: Data) => x[k]),
  })),
}));
const distribution = computed(() => ({
  tooltip: { trigger: "item" as const },
  series: [
    {
      type: "pie" as const,
      radius: ["45%", "75%"],
      label: { color: "#828eaa" },
      data: Object.entries(d.value.risk).map(([k, v]) => ({
        name: label(k, s.en),
        value: Number(v),
        itemStyle: {
          color:
            k === "High" ? "#f06275" : k === "Medium" ? "#efb656" : "#3bbda0",
        },
      })),
    },
  ],
}));
// 報表列的缺口代碼先轉成顯示文字，狀態欄位由表格統一轉換。
const reportRows = computed(() =>
  (d.value.items || []).map((x: Data) => ({
    ...x,
    gaps: (x.gaps || []).map((g: string) => gapLabel(g, s.en)),
  })),
);
function print() {
  window.print();
}
const journey = [
  ["需求與 AI 分析", "Request & AI analysis", "requirements"],
  ["影響分析", "Impact", "impact"],
  ["核准及建單", "Approve & create", "requirements"],
  ["關聯 PR", "Confirm PR", "github"],
  ["建置", "CI/CD", "ci"],
  ["案例", "Tests", "tests"],
  ["缺陷", "Defects", "defects"],
  ["追溯", "RTM", "trace"],
  ["整合測試", "SIT", "sit"],
  ["驗收", "UAT", "uat"],
  ["管理報表", "Reports", "reports"],
];
</script>
<template>
  <template v-if="page === 'demo'">
    <section class="panel pad" v-if="s.canEdit">
      <h2>{{ t("報表權限與變更管理", "Report permissions and changes") }}</h2>
      <p>
        {{
          t(
            "重新開啟案例會保留目前的進度。",
            "Reopening a case keeps its current progress.",
          )
        }}
      </p>
      <div class="row wrap">
        <button class="primary" @click="showcase()">
          {{ t("開啟報表權限案例", "Open permissions case") }}</button><button
          @click="showcase(true)"
        >
          {{ t("建立工作區副本", "Create a copy") }}
        </button>
      </div>
    </section>
    <section class="panel accentPanel col">
      <h2>{{ t("代理主管的七天權限", "Seven days of delegated access") }}</h2>
      <p>
        {{
          t(
            "從一則客戶需求開始，檢查歷史規格衝突，追蹤工程修正、複測與人工驗收。重新載入會保留進度。",
            "Follow one request from scope conflict to a code fix, retest and manual sign-off. Progress is saved.",
          )
        }}
      </p>
      <div class="row" v-if="s.canEdit">
        <button @click="load('delegate')">
          <PlayCircle />{{ t("載入旗艦案例", "Load flagship") }}
        </button>
      </div>
    </section>
    <section v-if="scenario" class="panel col">
      <div class="row between">
        <h2>{{ numberId(scenario.number) }} · {{ scenario.title }}</h2>
        <button v-if="s.canEdit" @click="load(chosen.split('-')[0], true)">
          {{ t("建立獨立副本", "Start a separate copy") }}
        </button>
      </div>
      <div class="jump row">
        <RouterLink
          v-for="([cn, en, path], i) in journey"
          :key="cn"
          :to="
            path === 'requirements'
              ? '/requirements/' + scenario.id
              : path === 'reports'
                ? '/reports'
                : '/' + path + '?rid=' + scenario.id
          "
          >{{ i + 1 }} · {{ t(cn, en) }}</RouterLink
        >
      </div>
      <p>
        {{
          t(
            "先分析需求並回答七天期限及跨部門限制。核准並建立工單後，在 GitHub 動態按「連結工作區儲存庫」。確認關聯，記錄測試失敗，再同步「工程修正」並確認新的 SHA，回到缺陷頁要求複測。",
            "Analyze the request and clarify the seven-day scope, then approve it and create the issue. On GitHub activity, connect the workspace repository and confirm the PR. Record a failed test, sync the fixed commit, confirm the new SHA and request a retest on Defects.",
          )
        }}
      </p>
    </section>
    <div class="cards">
      <article v-for="(name, code, i) in d.scenarios" :key="code" class="panel">
        <span class="tag">{{ String(Number(i) + 1).padStart(2, "0") }}</span>
        <h2>{{ s.en ? names[String(code)] : name }}</h2>
        <button v-if="s.canEdit" @click="load(String(code))">
          {{
            items.some((x) => x.demo === code)
              ? t("繼續案例", "Resume")
              : t("載入情境", "Load scenario")
          }}
          <ArrowUpRight />
        </button>
      </article></div
  ></template>
  <template v-else-if="page === 'reports'">
    <form class="panel col noPrint" @submit.prevent="fetchData">
      <div class="row">
        <button
          type="button"
          v-for="[k, cn, en] in types"
          :key="k"
          :class="{ chosen: (query.kind || 'executive') === k }"
          @click="
            query.kind = k;
            fetchData();
          "
        >
          {{ t(cn, en) }}
        </button>
      </div>
      <div class="row">
        <label
          >{{ t("起日", "From")
          }}<input type="date" v-model="query.start" /></label
        ><label
          >{{ t("迄日", "To") }}<input type="date" v-model="query.end"
        /></label>
        <label
          v-for="[k, cn, en] in [
            ['project', '專案', 'Project'],
            ['customer', '客戶', 'Customer'],
            ['owner', '負責人', 'Owner'],
          ]"
          :key="k"
          class="stretch"
          >{{ t(cn, en)
          }}<select v-model="query[k]">
            <option :value="undefined">{{ t("全部", "All") }}</option>
            <option v-for="x in d.options[k]" :key="x">{{ x }}</option>
          </select></label
        >
        <button class="primary">{{ t("套用", "Apply") }}</button>
      </div>
      <small v-if="pendingFilters" role="status" class="warn">{{
        t(
          "篩選尚未套用。請先按「套用」更新報表，再匯出或列印。",
          "Apply your filters to update the report before exporting or printing.",
        )
      }}</small>
    </form>
    <section class="panel row between">
      <div>
        <h2>{{ d.summary }}</h2>
        <small
          >{{
            t(
              "此處統計 Jira 工單。追蹤任務截止日請看",
              "For overdue tasks, open the",
            )
          }}
          <RouterLink class="link" to="/tasks"
            >{{ t("任務看板", "Task board") }} →</RouterLink
          >
        </small>
        <p class="sub">{{ d.recommendations.join(" · ") }}</p>
      </div>
      <div class="row noPrint">
        <button
          :disabled="pendingFilters"
          @click="download(appliedUrl + '&fmt=xlsx', 'SpecFlow.xlsx')"
        >
          Excel</button
        ><button :disabled="pendingFilters" @click="print">
          {{ t("列印 / PDF", "Print / PDF") }}
        </button>
      </div>
    </section>
    <div class="metrics">
      <div
        v-for="(x, k) in d.indicators"
        :key="k"
        :class="{ secondaryMetric: !showMore && !headline.includes(String(k)) }"
      >
        {{
          k === "high"
            ? t("高風險項目", "High-risk items")
            : k === "uat"
              ? t("驗收通過率", "Acceptance pass rate")
              : k === "overdue"
                ? t("Jira 工單逾期率", "Overdue Jira issues (%)")
                : k === "delivery"
                  ? t("Jira 工單完成率", "Jira issues completed (%)")
                  : k === "requirements"
                    ? t("需求總數", "Requirements")
                    : label(String(k), s.en)
        }}<b>{{ format(String(k), x) }}</b>
      </div>
    </div>
    <button
      class="ghost link noPrint"
      :aria-expanded="showMore"
      @click="showMore = !showMore"
    >
      {{
        showMore
          ? t("只看重點", "Show key metrics")
          : t("查看交付、測試及 AI 用量", "Show delivery, test and AI metrics")
      }}
    </button>
    <div class="pair">
      <section class="panel">
        <h2>{{ t("版本與缺陷趨勢", "Changes and defects") }}</h2>
        <Chart v-if="d.items.length" class="spark" :option="trend" />
        <p v-else class="empty">N/A</p>
      </section>
      <section class="panel">
        <h2>{{ t("風險分布", "Risk distribution") }}</h2>
        <Chart
          v-if="Object.keys(d.risk).length"
          class="spark"
          :option="distribution"
        />
        <p v-else class="empty">N/A</p>
      </section>
    </div>
    <div class="row">
      <span v-for="(v, k) in d.statuses" :key="k" class="tag"
        >{{ s.tr(String(k)) }} · {{ v }}</span
      >
    </div>
    <Grid
      class="noPrint"
      :rows="reportRows"
      :cols="{
        number: 'REQ',
        title: t('需求', 'Request'),
        version: 'v',
        status: t('狀態', 'Status'),
        jira: 'Jira',
        sit: 'SIT',
        uat: 'UAT',
        gaps: t('缺口', 'Gaps'),
      }"
      ><template #default="{ row }"
        ><RouterLink :to="'/trace?rid=' + row.id"
          >{{ t("查看明細", "View details") }} ↗</RouterLink
        ></template
      ></Grid
    >
    <div class="printOnly">
      <p v-for="x in reportRows" :key="x.id">
        {{ numberId(x.number) }} · {{ x.title }} · {{ s.enumLabel(x.status) }} ·
        {{ s.issueLabel(x.jira) }} · UAT {{ s.enumLabel(x.uat) }} ·
        {{ x.gaps.join(" · ") }}
      </p>
    </div>
  </template>
  <template v-else-if="page === 'audit'"
    ><Grid
      :rows="
        (d.items || []).map((x: Data) => ({ ...x, action: s.tr(x.action) }))
      "
      local-date="created_at"
      :cols="{
        created_at: t('本機時間', 'Local time'),
        user: t('操作人', 'Actor'),
        action: t('操作', 'Action'),
        requirement_id: t('需求', 'Request'),
        details: t('紀錄', 'Details'),
      }"
  /></template>
  <template v-else
    ><p class="answer">
      {{
        t(
          "以內建評估案例衡量 SpecFlow 規則引擎；外部模型與人工評分尚未執行。",
          "Measured on built-in evaluation cases for the SpecFlow rules engine. External model and human reviews are pending.",
        )
      }}
    </p>
    <div class="metrics">
      <div v-for="(v, k) in d.metrics" :key="k">
        {{ metricLabel(String(k)) }}<b>{{ metricValue(String(k), v) }}</b>
      </div>
    </div>
    <section v-if="d.groups" class="panel evaluationGroups">
      <table>
        <thead>
          <tr>
            <th>{{ t("評估項目", "Task") }}</th>
            <th>{{ t("案例數", "Cases") }}</th>
            <th>{{ t("規則引擎完全正確", "Rules engine exact") }}</th>
            <th>
              {{ t("基準（無規則）完全正確", "Baseline exact (no rules)") }}
            </th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="(n, k) in d.groups" :key="k">
            <td>{{ groupLabel(String(k)) }}</td>
            <td>{{ n }}</td>
            <td>{{ d.per_group_exact?.[k] ?? "—" }}</td>
            <td>{{ d.baselines?.[k]?.exact ?? "—" }}</td>
          </tr>
        </tbody>
      </table>
    </section></template
  >
</template>

<style scoped>
.evaluationGroups {
  overflow-x: auto;
}
@media screen {
  .metrics .secondaryMetric {
    display: none;
  }
}
</style>
