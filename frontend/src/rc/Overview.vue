<script setup lang="ts">
import { useRouter } from "vue-router";
import { computed, ref } from "vue";
import { useStore, numberId, type Data } from "../store";
import { useRc, label, download, pct, asText } from "./shared";
import Grid from "./Grid.vue";
import Chart from "../Chart.vue";
import { ArrowUpRight, PlayCircle } from "lucide-vue-next";
const s = useStore(),
  { t } = s,
  { data: d, run, page, items, query, url, fetchData } = useRc();
const router = useRouter();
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
const format = (k: string, v: any) =>
  [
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
            "虛構資料僅供練習，開啟既有範例會保留進度。",
            "Fictional records for practice. Existing progress is preserved.",
          )
        }}
      </p>
      <div class="row wrap">
        <button class="primary" @click="showcase()">
          {{ t("開啟報表權限案例", "Open permissions case") }}</button
        ><button @click="showcase(true)">
          {{ t("建立範例副本", "Create a copy") }}
        </button>
      </div>
    </section>
    <section class="panel accentPanel col">
      <h2>{{ t("代理主管的七天權限", "Seven days of delegated access") }}</h2>
      <p>
        {{
          t(
            "從一則客戶需求開始，檢查歷史規格衝突，追蹤工程修正、複測與人工驗收。示範資料獨立標記，重複載入會保留進度。",
            "Follow one request from scope conflict to a code fix, retest and manual sign-off. Reloading a demo preserves your progress.",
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
          {{ t("開新副本演練", "Start a separate copy") }}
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
            "先分析需求並回答七天期限及跨部門限制。核准並建立 Mock Jira 後，在 GitHub 動態按「載入示範 PR」。確認關聯，記錄測試失敗，再同步「工程修正」並確認新的 SHA，回到缺陷頁要求複測。",
            "Analyze the request, clarify the seven-day scope, then approve and create a mock Jira issue. Load the demo PR, confirm it, record a failed test, sync the fixed commit and confirm the new SHA. Request a retest on Defects.",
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
    </form>
    <section class="panel row between">
      <div>
        <h2>{{ d.summary }}</h2>
        <p class="sub">{{ d.recommendations.join(" · ") }}</p>
      </div>
      <div class="row noPrint">
        <button @click="download(url + '&fmt=xlsx', 'SpecFlow.xlsx')">
          Excel</button
        ><button @click="print">{{ t("列印 / PDF", "Print / PDF") }}</button>
      </div>
    </section>
    <div class="metrics">
      <div v-for="(x, k) in d.indicators" :key="k">
        {{
          k === "requirements"
            ? t("需求總數", "Requirements")
            : label(String(k), s.en)
        }}<b>{{ format(String(k), x) }}</b>
      </div>
    </div>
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
      :rows="d.items"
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
          >{{ t("下鑽", "Explore") }} ↗</RouterLink
        ></template
      ></Grid
    >
    <div class="printOnly">
      <p v-for="x in d.items" :key="x.id">
        {{ numberId(x.number) }} · {{ x.title }} · {{ x.status }} ·
        {{ x.jira }} · UAT {{ x.uat }} · {{ x.gaps.join(" · ") }}
      </p>
    </div>
  </template>
  <template v-else-if="page === 'audit'"
    ><Grid
      :rows="d.items"
      :cols="{
        created_at: 'UTC',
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
          "本機合成案例評估，Live 模型與真人評分尚未執行。",
          "Local synthetic evaluation. Live and human assessments pending.",
        )
      }}
    </p>
    <div class="metrics">
      <div v-for="(v, k) in d.metrics" :key="k">
        {{ k }}<b>{{ v ?? "N/A" }}</b>
      </div>
    </div>
    <p>{{ asText(d.groups) }}</p></template
  >
</template>
