<script setup lang="ts">
import { computed, ref } from "vue";
import {
  AlertTriangle,
  MessagesSquare,
  Timer,
  ClipboardCheck,
  ArrowRight,
  Globe2,
  Square,
  Search,
  FileText,
  X,
  Presentation,
  GitCompareArrows,
  Printer,
  Sparkles,
} from "lucide-vue-next";
import { useStore } from "../store";
import {
  filterRecords,
  number,
  status,
  english,
  englishTask,
  riskNames,
  type Snapshot,
  type Metric,
  type RecordItem,
} from "./data";
const { sample } = defineProps<{ sample: Snapshot }>();
defineEmits<{ end: [] }>();
const s = useStore(),
  { t } = s,
  tab = ref(0),
  metric = ref<Metric | "">(""),
  search = ref("");
const counts = [
  { key: "late", zh: "已逾期", en: "Overdue", icon: AlertTriangle },
  { key: "confirm", zh: "待確認", en: "To clarify", icon: MessagesSquare },
  { key: "progress", zh: "開發中", en: "In development", icon: Timer },
  { key: "accept", zh: "待驗收", en: "To accept", icon: ClipboardCheck },
] as const;
const views = computed(() => [
  t("工作總覽", "Overview"),
  t("需求管理", "Requirements"),
  t("專案追蹤", "Projects"),
]);
const shown = computed(() =>
  filterRecords(sample.records, metric.value, search.value),
);
const selected = ref<RecordItem>();
const dialog = ref<HTMLDialogElement>();
const reportEnglish = ref(false);
const showChange = ref(false);
function inspect(record?: RecordItem) {
  selected.value = record;
  reportEnglish.value = s.en;
  showChange.value = false;
  dialog.value?.showModal();
  dialog.value?.scrollTo(0, 0);
}
function printReport() {
  window.print();
}
function switchView(i: number) {
  tab.value = i;
  metric.value = "";
  search.value = "";
}
function title(x: RecordItem) {
  return s.en
    ? english[x.number - 1]
    : (tab.value === 2 ? x.project : x.title).replace(/^Demo · /, "");
}
function next(x: RecordItem) {
  if (x.accept)
    return t(
      "請業務確認下載結果，記錄驗收決定。",
      "Ask business users to verify downloads and record acceptance.",
    );
  if (x.late)
    return t(
      "先確認代理權限，再驗證跨部門限制。",
      "Confirm delegation rules before testing access.",
    );
  return t(
    "重現匯出錯誤，修復後重跑測試。",
    "Reproduce the export error, fix it and rerun the tests.",
  );
}
</script>
<template>
  <div class="present">
    <header class="pTop">
      <div class="brand">
        <img src="/logo.svg" alt="" /><span>SpecFlow <b>AI</b></span>
      </div>
      <div class="pToolbar">
        <span class="tag"><Presentation />{{ t("唯讀展示", "Read only") }}</span
        ><button aria-label="Language" class="ghost" @click="s.en = !s.en">
          <Globe2 />{{ s.en ? "繁中" : "EN" }}
        </button>
        <button @click="$emit('end')">
          <Square />{{ t("結束展示", "End presentation") }}
        </button>
      </div>
    </header>
    <main>
      <div class="pNav">
        <button
          v-for="(name, i) of views"
          :key="i"
          :aria-pressed="i === tab"
          @click="switchView(i)"
        >
          {{ name }}
        </button>
      </div>
      <div class="pTitle">
        <div>
          <h1>{{ views[tab] }}</h1>
          <p class="muted">
            {{ t("唯讀快照", "Read-only snapshot") }} · {{ sample.date }}
          </p>
        </div>
        <button class="primary" @click="inspect()">
          <FileText />{{ t("查看週報", "Weekly report") }}
        </button>
      </div>
      <section v-if="tab === 0" class="pCounts">
        <button
          v-for="c in counts"
          :key="c.key"
          :class="c.key"
          :aria-pressed="metric === c.key"
          @click="metric = metric === c.key ? '' : c.key"
        >
          <span><component :is="c.icon" />{{ t(c.zh, c.en) }}</span
          ><b>{{ sample.records.filter((x) => x[c.key]).length }}</b>
        </button>
      </section>
      <button
        v-if="tab === 0"
        class="suggest"
        @click="inspect(sample.records.find((x) => x.proposal))"
      >
        <Sparkles /><span
          ><strong>{{ t("AI 工作建議", "AI suggestion") }}</strong
          >{{
            t(
              "先處理逾期的報表權限，再安排營運報表驗收。",
              "Clarify overdue permissions first, then arrange acceptance for the operations report.",
            )
          }}</span
        ><ArrowRight />
      </button>
      <section class="pRows">
        <div class="pTools">
          <h2>
            {{ tab === 0 ? t("下一步行動", "Next actions") : views[tab] }} ·
            {{ shown.length }}
          </h2>
          <label
            ><Search /><input
              type="search"
              v-model="search"
              :placeholder="
                t('搜尋項目、工單或負責人', 'Search items, tickets or owners')
              "
              :aria-label="t('搜尋', 'Search')"
          /></label>
        </div>
        <button
          v-for="x in shown"
          class="pRow"
          :key="x.number"
          @click="inspect(x)"
        >
          <span class="topic"
            ><small>{{ number(x) }} · {{ x.owner }}</small
            ><strong>{{ title(x) }}</strong></span
          >
          <span class="taskNext">
            <template v-if="tab === 2"
              >{{ t("開發進度", "Development") }} {{ x.finished }} /
              {{ x.units }} · {{ riskNames[x.risk][s.en ? 1 : 0] }}<br />{{
                s.issueLabel(x.jira) || t("未建單", "No ticket")
              }}
              {{ s.enumLabel(x.jira_status) }} · UAT
              {{ s.enumLabel(x.uat) }}</template
            >
            <template v-else>{{ tab === 0 ? next(x) : x.original }}</template>
          </span>
          <span class="pDue">{{
            x.due || t("未排期", "Unscheduled")
          }}</span><span
            class="tag"
            :class="{ late: x.late, accept: x.accept }"
            >{{ status(x, s.en) }}</span
          ><ArrowRight />
        </button>
        <div v-if="!shown.length" class="pEmpty">
          {{ t("沒有符合條件的項目", "No matches")
          }}<button @click="switchView(tab)">
            {{ t("清除篩選", "Clear filters") }}
          </button>
        </div>
      </section>
    </main>
    <dialog ref="dialog" aria-labelledby="pHeading">
      <div class="pHead">
        <h2 id="pHeading">
          {{ selected ? title(selected) : t("專案週報", "Weekly progress") }}
        </h2>
        <button
          :aria-label="t('關閉', 'Close')"
          class="ghost"
          @click="dialog?.close()"
        >
          <X />
        </button>
      </div>
      <div class="pBody">
        <template v-if="selected">
          <small
            >{{ number(selected) }} · {{ selected.owner }} ·
            {{ status(selected, s.en) }}</small
          >
          <h3>{{ t("客戶想要什麼", "Customer request") }}</h3>
          <p>{{ selected.original }}</p>
          <h3>{{ t("還需要確認什麼", "Open questions") }}</h3>
          <p v-for="q in selected.questions" :key="q">{{ q }}</p>
          <p v-if="!selected.questions.length">{{ next(selected) }}</p>
          <h3>{{ t("交付與驗收", "Delivery and acceptance") }}</h3>
          <p>
            {{ s.issueLabel(selected.jira) || t("尚未建單", "No Jira ticket") }}
            {{ s.enumLabel(selected.jira_status) }} · UAT
            {{ s.enumLabel(selected.uat) }}
          </p>
          <p v-if="selected.accept" class="comment">
            {{
              t(
                "Jira 已完成，仍需使用者驗收。",
                "Jira is done. User acceptance is still pending.",
              )
            }}
          </p>
          <p v-for="a of selected.tasks" :key="a.title">
            {{ a.due }} ·
            {{ s.en ? englishTask[a.title] || a.title : a.title }} ·
            {{ a.owner }} {{ a.blocked ? t("（受阻）", "(blocked)") : "" }}
          </p>
          <h3>{{ t("風險與處理", "Risk and mitigation") }}</h3>
          <p v-for="r of selected.risks" :key="r.issue">
            {{ r.issue }}。{{ r.mitigation }}。
          </p>
          <template v-if="selected.proposal">
            <button
              class="compare"
              :aria-expanded="showChange"
              @click="showChange = !showChange"
            >
              <GitCompareArrows />{{
                showChange
                  ? t("收合變更影響", "Hide change impact")
                  : t("查看變更影響", "Review change impact")
              }}
            </button>
            <div class="insight" v-if="showChange">
              <strong>{{ t("客戶追加的需求", "Proposed change") }}</strong>
              <p>{{ selected.proposal }}</p>
              <p v-if="selected.signals?.includes('access')">
                {{
                  t(
                    "權限範圍增加代理主管，需核對代理名單及所屬部門。",
                    "Verify each delegate’s role and department before granting access.",
                  )
                }}
              </p>
              <p v-if="selected.signals?.includes('time')">
                {{
                  t(
                    "補測七天期限，確認到期後會拒絕下載。",
                    "Test the seven-day boundary and deny downloads after expiry.",
                  )
                }}
              </p>
            </div></template
          >
          <h3>{{ t("驗收條件", "Acceptance criteria") }}</h3>
          <ol>
            <li v-for="a in selected.checks" :key="a">{{ a }}</li>
          </ol>
        </template>
        <template v-else>
          <div class="pPrint row">
            <button @click="reportEnglish = !reportEnglish">
              {{ reportEnglish ? "繁體中文" : "English" }}</button><button
              @click="printReport"
            >
              <Printer />{{ t("列印", "Print") }}
            </button>
          </div>
          <pre>{{ reportEnglish ? sample.weekly.en : sample.weekly.zh }}</pre>
        </template>
      </div>
    </dialog>
  </div>
</template>
<style scoped src="./presentation.css"></style>
