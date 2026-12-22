<script setup lang="ts">
import { ref, computed, onMounted, onBeforeUnmount } from "vue";
import { useRoute, onBeforeRouteLeave } from "vue-router";
import {
  ArrowLeft,
  History,
  FileText,
  Edit3,
  Sparkles,
  Check,
  Save,
  X,
  Layers,
  RefreshCw,
  MessagesSquare,
  Send,
  Clock3,
} from "lucide-vue-next";
import {
  useStore,
  copy,
  numberId,
  blank,
  valid,
  priorities,
  type Data,
} from "./store";
import DeliveryPanel from "./DeliveryPanel.vue";
import ActivityTimeline from "./ActivityTimeline.vue";
import { stamp } from "./delivery";
import { ListChecks, Activity } from "lucide-vue-next";
import Badge from "./Badge.vue";
import Fields from "./Fields.vue";
import ChangeReview from "./focus/ChangeReview.vue";
import Checklist from "./focus/Checklist.vue";
import Modal from "./Modal.vue";
const s = useStore(),
  { t } = s,
  path = "/requirements/" + useRoute().params.id;
const route = useRoute();
const allTabs = computed(
  () =>
    [
      ["overview", t("需求總覽", "Requirement overview"), ListChecks],
      ["analysis", t("AI 分析", "AI analysis"), Sparkles],
      ["delivery", t("Jira 交付", "Jira delivery"), Layers],
      ["versions", t("歷史版本", "Version history"), History],
      ["timeline", t("活動時間軸", "Activity timeline"), Activity],
    ] as const,
);
const tabs = computed(() =>
  allTabs.value.filter(([key]) =>
    ["overview", "analysis", "delivery"].includes(key),
  ),
);
const extraTabs = computed(() =>
  allTabs.value.filter(([key]) => ["versions", "timeline"].includes(key)),
);
const tab = computed(
  () => allTabs.value.find((x) => x[0] === route.query.tab)?.[0] || "analysis",
);
const doc = ref<Data>(),
  result = ref<Data>(),
  view = ref<Data>(),
  preview = ref<Data>(),
  examples = ref<Data[]>([]),
  original = ref(blank());
const modal = ref(""),
  editing = ref(""),
  comment = ref(""),
  scenario = ref("success");
const riskLabels: Record<string, string> = {
  level: "等級",
  probability: "機率",
  impact: "影響",
  mitigation: "對策",
  owner: "負責人",
};
const technical = ref(route.query.details === "1");
const sections = [
  ["summary", "客戶需要什麼？", "What does the customer need?"],
  ["questions", "還有哪些問題需要確認？", "What needs clarification?"],
  ["risks", "可能有哪些風險？", "What could go wrong?"],
  ["criteria", "如何確認完成？", "How will we verify completion?"],

  ["objective", "商業目的", "Business objective"],
  ["story", "使用者故事", "User story"],
  ["functional", "功能需求", "Functional requirements"],
  ["nonfunctional", "非功能需求", "Non-functional requirements"],
  ["missing", "資訊缺口", "Missing information"],

  ["impact", "技術影響分析", "Technical impact"],

  ["priority", "優先順序建議", "Priority recommendation"],
  ["jira", "Jira 議題預覽", "Jira issue preview"],
];
const labels: Record<string, string[]> = {
  approve: ["核准需求", "Approve"],
  reject: ["退回需求", "Reject"],
  jira: ["建立 Jira 議題", "Create Jira issue"],
  regenerate: ["重新分析", "Regenerate"],
  original: ["編輯原始需求", "Edit original"],
  history: ["歷史版本", "Version history"],
  raw: ["AI 原始輸出", "Raw AI output"],
  reconcile: ["對帳", "Reconcile"],
  absent: ["確認遠端無建單", "Verify issue is absent"],
  recover: ["解除分析鎖定", "Recover analysis"],
  discard: ["捨棄修改", "Discard changes"],
};
function name(key: string) {
  if (key === "absent" && doc.value?.issue?.mode === "Mock")
    return t("確認工作區未建單", "Confirm no local issue");
  return t(labels[key][0], labels[key][1]);
}
const issueScenarios = [
  ["success", "建單成功", "Issue created"],
  ["failure", "建單失敗", "Creation failed"],
  ["forbidden", "權限不足", "Permission denied"],
  ["timeout", "建單逾時", "Request timed out"],
  ["lost", "建單成功但未收到回應", "Issue created but response lost"],
] as const;
const errorMessage = computed(() => {
  const key = doc.value?.error;
  if (doc.value?.issue?.mode === "Mock") {
    if (key === "No match. Verify remotely.")
      return t("工作區查無此工單，請確認後再重試。", "No local issue found. Confirm before retrying.");
    if (key === "Verified absent")
      return t("已確認工作區未建單，可手動重試。", "No local issue exists. You can retry.");
    if (key === "Mock · Timeout")
      return t("建單逾時，請先對帳，避免重複建單。", "Request timed out. Reconcile before retrying.");
    if (key === "Mock · forbidden")
      return t("沒有建立工單的權限。", "Permission denied for issue creation.");
    if (key === "Mock · failure")
      return t("建立工單失敗，請重試。", "Issue creation failed. Please retry.");
  }
  return s.tr(key);
});
const dirty = computed(
  () => JSON.stringify(doc.value?.result) !== JSON.stringify(result.value),
);
const locked = computed(
  () =>
    !s.canEdit ||
    ["Analyzing", "Jira Creating", "Jira Unknown"].includes(doc.value?.status),
);
const approved = computed(() =>
  ["Approved", "Jira Failed"].includes(doc.value?.status),
);
const sample = computed(
  () =>
    examples.value.find((x) => x.original === doc.value?.input.original)
      ?.sample,
);
function accept(value: Data) {
  doc.value = value;
  if (!value.result) technical.value = false;
  result.value = copy(value.result);
  editing.value = "";
}
async function load() {
  accept(await s.api(path));
}
let poll: number;
onMounted(async () => {
  await load();
  examples.value = await s.api("/examples");
  poll = window.setInterval(() => {
    if (!s.busy && ["Analyzing", "Jira Creating"].includes(doc.value?.status))
      load();
  }, 5000);
});
onBeforeUnmount(() => clearInterval(poll));
onBeforeRouteLeave(
  () =>
    !dirty.value || confirm(t("放棄未儲存的編輯？", "Discard unsaved edits?")),
);
function items(key: string): Data[] {
  const x = result.value![key];
  return Array.isArray(x) ? x : [x];
}
async function history(n: number) {
  view.value = await s.api(path + "/versions/" + n);
  modal.value = "history";
}
async function open(key: string) {
  if (key === "jira") {
    preview.value = await s.api(path + "/preview");
    scenario.value = "success";
  }
  if (key === "original") original.value = copy(doc.value!.input);
  modal.value = key;
}
async function action(key: string) {
  if (s.busy || !doc.value) return;
  const paid = s.me?.owner_bedrock === true;
  if (key === "analyze" && paid && !confirm(s.inferenceNotice)) return;
  modal.value = "";
  if (key === "discard") {
    accept(doc.value);
    return;
  }
  const revision = doc.value.revision;
  const send = (url: string, data: Data = {}, method = "POST") =>
    s.api(path + url, method, { revision, ...data });
  let next;
  if (key === "save")
    next = await send("/review", { result: result.value }, "PATCH");
  if (key === "original")
    next = await send(
      "",
      { ...original.value, delivery: original.value.delivery || null },
      "PUT",
    );
  if (["regenerate", "analyze", "failure"].includes(key)) {
    const answers = Object.fromEntries(
      (result.value?.questions || []).map((q: Data) => [q.id, q.answer]),
    );
    if (dirty.value) {
      accept(await send("/review", { result: result.value }, "PATCH"));
    }
    next = await s.api(path + "/analyze", "POST", {
      revision: doc.value.revision,
      answers,
      simulate_failure: key === "failure",
      ...(paid ? { confirm_bedrock: true } : {}),
    });
  }
  if (key === "approve" || key === "reject")
    next = await send("/decision?approve=" + (key === "approve"));
  if (key === "jira")
    next = await send("/jira", { confirm: true, scenario: scenario.value });
  if (["reconcile", "absent"].includes(key))
    next = await send("/reconcile", { verified_absent: key === "absent" });
  if (key === "recover") next = await send("/recover");
  if (key === "feedback") {
    const data = await send("/feedback", { content: comment.value });
    doc.value.feedback = data.feedback;
    comment.value = "";
  } else accept(next);
  if (!doc.value.error)
    s.success(t("已更新", "Updated") + " · " + s.tr(doc.value.status));
}
function updateLabels(item: Data, e: Event) {
  item.labels = (e.target as HTMLInputElement).value
    .split(/[,， ]+/)
    .filter(Boolean);
}
</script>
<template>
  <div v-if="doc" class="review">
    <RouterLink to="/requirements" class="row back"
      ><ArrowLeft />{{ t("需求清單", "Requirements") }}</RouterLink
    >
    <div class="pageHead">
      <div class="row wrap">
        <span class="muted"
          >{{ numberId(doc.number) }} · v{{ doc.version }}</span
        ><Badge :value="doc.status" /><small v-if="dirty" class="link">{{
          t("尚未儲存", "Unsaved changes")
        }}</small>
      </div>
      <h1>{{ s.displayName(doc.input.title) }}</h1>
      <p>
        {{ s.displayName(doc.input.customer) }} ·
        {{ s.displayName(doc.input.project) }}
      </p>
    </div>
    <div
      v-if="technical || !result || tab !== 'analysis'"
      class="reviewTabs"
      role="tablist"
      :aria-label="t('需求詳情', 'Requirement details')"
    >
      <RouterLink
        v-for="[k, title, icon] in tabs"
        :key="k"
        role="tab"
        :aria-selected="k === tab"
        :to="{ path, query: { tab: k } }"
        replace
        ><component :is="icon" />{{ title }}</RouterLink
      >
      <details
        class="reviewMoreTabs"
        :open="['versions', 'timeline'].includes(tab)"
      >
        <summary>{{ t("更多", "More") }}</summary>
        <div>
          <RouterLink
            v-for="[k, title, icon] in extraTabs"
            :key="k"
            role="tab"
            :aria-selected="k === tab"
            :to="{ path, query: { tab: k } }"
            replace
            ><component :is="icon" />{{ title }}</RouterLink
          >
        </div>
      </details>
    </div>
    <div class="jump row wrap reviewTools">
      <ChangeReview
        v-if="!locked || result"
        :doc="doc"
        :dirty="dirty"
        :expanded="technical || !result"
        @updated="load"
      />
      <div v-if="technical || !result" class="reviewPrimaryLinks">
        <RouterLink
          v-for="[slug, cn, en] in [
            ['tasks', '分派與追蹤', 'Team tasks'],
            ['impact', '變更影響', 'Change impact'],
            ['uat', '使用者驗收', 'UAT'],
          ]"
          :key="slug"
          :to="'/' + slug + '?rid=' + doc.id"
          >{{ t(cn, en) }}</RouterLink
        >
      </div>
      <details class="reviewEvidence">
        <summary>{{ t("工程證據", "Engineering evidence") }}</summary>
        <div class="reviewEvidenceLinks">
          <RouterLink
            v-for="[slug, cn, en] in [
              ['github', 'GitHub', 'GitHub'],
              ['ci', 'CI/CD', 'CI/CD'],
              ['tests', '測試管理', 'Tests'],
              ['trace', '追溯矩陣', 'Traceability'],
            ]"
            :key="slug"
            :to="'/' + slug + '?rid=' + doc.id"
            >{{ t(cn, en) }}</RouterLink
          >
        </div>
      </details>
      <button
        v-if="tab === 'analysis' && result"
        class="ghost link"
        :aria-expanded="technical"
        @click="technical = !technical"
      >
        {{
          technical
            ? t("收合詳細資訊", "Hide details")
            : t("查看完整規格", "View full specification")
        }}
      </button>
    </div>
    <p
      v-if="
        technical && !s.me?.demo && s.me?.ai === 'Mock' && tab === 'analysis'
      "
      class="hint"
    >
      {{
        t(
          "本機規則產生草稿，請逐項核對。你可以直接分派任務，不需要先建 Jira 工單。",
          "Local rules generate drafts for review. Assign tasks without creating a Jira issue.",
        )
      }}
    </p>
    <p v-if="tab === 'analysis' && doc.ai?.provider === 'Bedrock'" class="hint">
      Amazon Bedrock · {{ doc.ai.model }} ·
      {{ t("分析草稿，請核對原文", "Draft for review") }}
    </p>
    <div v-if="tab === 'analysis'" class="toolbar row wrap">
      <template v-if="s.canEdit">
        <button
          v-if="!locked"
          :disabled="!!s.busy"
          :class="{ primary: !result }"
          @click="result ? open('regenerate') : action('analyze')"
        >
          <Sparkles />{{
            result ? name("regenerate") : t("AI 分析", "Analyze with AI")
          }}
        </button>
        <button
          v-if="result && !locked"
          :disabled="!!s.busy || (!dirty && doc.status !== 'Rejected')"
          @click="action('save')"
        >
          <Save />{{ t("儲存草稿", "Save draft") }}
        </button>
        <button v-if="dirty" :disabled="!!s.busy" @click="open('discard')">
          {{ name("discard") }}
        </button>
        <template v-if="doc.status.startsWith('Pending')">
          <button :disabled="!!s.busy || dirty" @click="open('reject')">
            <X />{{ name("reject") }}
          </button>
          <button
            class="primary"
            :disabled="doc.status !== 'Pending Review' || !!s.busy || dirty"
            @click="open('approve')"
          >
            <Check />{{ name("approve") }}
          </button></template
        >
        <button
          v-if="result && (s.me?.demo || s.me?.jira === 'Live')"
          :class="{ primary: approved }"
          :disabled="!approved || dirty || !!s.busy || !s.me?.jira_enabled"
          @click="open('jira')"
        >
          <Layers />{{ name("jira") }}
        </button>
        <template v-if="['Jira Creating', 'Jira Unknown'].includes(doc.status)"
          ><button :disabled="!!s.busy" @click="action('reconcile')">
            <RefreshCw />{{ name("reconcile") }}
          </button>
          <button
            v-if="doc.error === 'No match. Verify remotely.'"
            :disabled="!!s.busy"
            @click="open('absent')"
          >
            {{ name("absent") }}
          </button></template
        >
        <button v-if="doc.status === 'Analyzing'" @click="open('recover')">
          {{ name("recover") }}
        </button>
      </template>
      <button
        v-if="technical"
        class="ghost ml-auto"
        @click="history(doc.version)"
      >
        <History />{{ name("history") }}
      </button>
    </div>
    <p v-if="doc.status === 'Analyzing'" role="status" class="hint">
      {{
        t(
          "分析進行中，結果會自動更新。你可以先離開此頁，稍後再回來查看。",
          "Analysis in progress. Results refresh automatically. You can leave this page and return later.",
        )
      }}
    </p>
    <p v-if="doc.error" class="warn">{{ errorMessage }}</p>
    <div v-if="doc.issue && tab === 'analysis'" class="hint">
      {{
        doc.issue.mode === "Mock"
          ? t("模擬工單", "Simulated issue")
          : doc.issue.mode
      }}
      · {{ s.tr(doc.issue.status) }} ·
      {{ doc.issue.attempts }}
      {{ t("次嘗試", doc.issue.attempts === 1 ? "attempt" : "attempts") }}　
      <a
        v-if="doc.issue.key && doc.issue.mode === 'Live'"
        :href="doc.issue.url"
        target="_blank"
        rel="noopener"
        class="link"
        >{{ doc.issue.key }} ↗</a
      >
      <b v-else>{{
        s.issueLabel(doc.issue.key, doc.issue.mode) || doc.issue.marker
      }}</b>
    </div>
    <Checklist
      v-if="
        result &&
        ((technical && tab === 'analysis') ||
          ['overview', 'delivery'].includes(tab))
      "
      :key="doc.revision"
      :rid="doc.id"
    />
    <DeliveryPanel
      v-if="tab === 'delivery'"
      :rid="doc.id"
      :issue-id="
        typeof route.query.issue === 'string' ? route.query.issue : undefined
      "
    />
    <ActivityTimeline v-else-if="tab === 'timeline'" :rid="doc.id" />
    <section v-else-if="tab === 'versions'" class="panel pad">
      <h2 class="row"><History />{{ t("歷史版本", "Version history") }}</h2>
      <p class="muted">
        {{
          t(
            "選擇版本，檢查原文、分析結果與對應工單。",
            "Select a version to inspect the original input, analysis and issue.",
          )
        }}
      </p>
      <button
        class="option"
        v-for="v in doc.history"
        :key="v.number"
        @click="history(v.number)"
      >
        <span
          >v{{ v.number }} · {{ s.tr(v.action) }}
          {{ v.number === doc.version ? t("（最新）", "(latest)") : "" }}</span
        >
        <small>{{ stamp(v.created_at) }}</small>
      </button>
    </section>
    <div
      v-else
      class="split"
      :class="{ briefReview: result && !technical && tab === 'analysis' }"
    >
      <div v-show="!result || technical || tab !== 'analysis'" class="original">
        <section class="panel pad">
          <header class="row between">
            <h2 class="row">
              <FileText />{{ t("原始需求", "Original request") }}
            </h2>
            <button
              v-if="!locked"
              :disabled="dirty || !!s.busy"
              class="ghost"
              aria-label="Edit original"
              @click="open('original')"
            >
              <Edit3 />
            </button>
          </header>
          <dl>
            <dt>{{ t("客戶", "Customer") }}</dt>
            <dd>{{ doc.input.customer }}</dd>
            <dt>{{ t("專案", "Project") }}</dt>
            <dd>{{ doc.input.project }}</dd>
            <dt>{{ t("來源", "Source") }}</dt>
            <dd>{{ s.tr(doc.input.source) }}</dd>
            <dt>{{ t("期望交付日", "Requested date") }}</dt>
            <dd>{{ doc.input.delivery || "—" }}</dd>
            <dt>{{ t("負責人", "Owner") }}</dt>
            <dd>{{ doc.owner }}</dd>
          </dl>
          <p class="quote">{{ doc.input.original }}</p>
          <div v-for="(a, q) in doc.ai?.inputs.answers" :key="q" class="note">
            <small>{{ q }}</small>
            <p>{{ a }}</p>
          </div>
          <details v-if="s.me?.demo && s.me?.ai === 'Mock' && s.canEdit && !locked">
            <summary>{{ t("模擬分析選項", "Simulation options") }}</summary>
            <button :disabled="dirty || !!s.busy" @click="action('failure')">
              {{ t("模擬分析失敗", "Simulate AI failure") }}
            </button>
          </details>
        </section>
        <section class="panel pad">
          <h2 class="row">
            <MessagesSquare />{{ t("技術回饋", "Technical feedback") }}
          </h2>
          <div v-for="x in doc.feedback" :key="x.created_at" class="note">
            <small>{{ x.name }}</small>
            <p>{{ x.content }}</p>
          </div>
          <p v-if="!doc.feedback.length" class="muted">
            {{ t("尚無回饋", "No feedback yet") }}
          </p>
          <form
            v-if="s.me?.role !== 'Viewer'"
            class="row"
            @submit.prevent="action('feedback')"
          >
            <input
              v-model="comment"
              maxlength="4000"
              :placeholder="t('新增留言', 'Add a comment')"
            /><button aria-label="Send" :disabled="!comment.trim() || !!s.busy">
              <Send />
            </button>
          </form>
        </section>
        <section class="panel pad">
          <details>
            <summary><Clock3 />{{ t("活動紀錄", "Activity log") }}</summary>
            <div v-for="x in doc.events" :key="x.created_at" class="note">
              <small>{{
                new Date(x.created_at + "Z").toLocaleString()
              }}</small>{{ x.name }} · {{ s.tr(x.action) }}
            </div>
          </details>
        </section>
      </div>
      <section v-if="tab === 'overview'" class="panel pad overview">
        <h2>{{ t("需求總覽", "Requirement overview") }}</h2>
        <dl>
          <dt>{{ t("審核與建單", "Review & creation") }}</dt>
          <dd>{{ s.tr(doc.status) }}</dd>
          <dt>{{ t("優先順序", "Priority") }}</dt>
          <dd>{{ s.tr(doc.priority) }}</dd>
          <dt>{{ t("目前版本工單", "Issue for this version") }}</dt>
          <dd>{{ s.issueLabel(doc.issue?.key, doc.issue?.mode) || "—" }}</dd>
          <dt>{{ t("驗收條件", "Acceptance criteria") }}</dt>
          <dd>{{ doc.result?.criteria?.length || 0 }}</dd>
        </dl>
        <h3>{{ t("已儲存的摘要", "Saved summary") }}</h3>
        <p>
          {{ doc.result?.summary?.content || t("尚未分析", "No analysis yet") }}
        </p>
        <template v-if="doc.result"
          ><h3>{{ t("使用者故事", "User story") }}</h3>
          <p class="quote">{{ doc.result.story.content }}</p>
          <h3>{{ t("功能需求", "Functional requirements") }}</h3>
          <p v-for="f in doc.result.functional" :key="f.id">
            <b>{{ f.id }}</b> · {{ f.content }}
          </p></template
        >
        <div class="row wrap">
          <RouterLink
            class="btn primary"
            :to="{ path, query: { tab: 'analysis' } }"
            ><Sparkles />{{
              t("AI 分析與審核", "AI analysis & review")
            }}</RouterLink
          ><RouterLink class="btn" :to="{ path, query: { tab: 'delivery' } }"
            ><Layers />{{ t("Jira 交付", "Jira delivery") }}</RouterLink
          >
        </div>
      </section>
      <section v-else-if="result" class="panel analysis">
        <header class="row between wrap">
          <div>
            <h2 class="row">
              <Sparkles />{{ t("AI 分析與審核", "AI analysis & review") }}
            </h2>
            <small v-if="!technical">{{
              doc.ai.provider === "Mock"
                ? t(
                    "本機規則草稿，請核對內容",
                    "Local draft · Review before approval",
                  )
                : t("AI 草稿，請核對內容", "AI draft · Review before approval")
            }}</small>
            <small v-else
              >{{
                doc.ai.provider === "Mock"
                  ? t("本機規則草稿", "Local rule-based draft")
                  : doc.ai.provider + " · " + doc.ai.model
              }}
              · {{ doc.ai.prompt_version }} ·
              {{ new Date(doc.ai.created_at + "Z").toLocaleString() }}</small
            >
          </div>
          <button v-if="technical" @click="open('raw')">
            {{ name("raw") }}
          </button>
        </header>
        <a
          v-if="doc.status === 'Pending Clarification'"
          class="warn block"
          href="#questions"
          >{{
            t(
              "請先回答必要問題，再重新分析並核准。",
              "Answer blocking questions and regenerate before approval.",
            )
          }}
          ↓</a
        >
        <div
          v-for="([key, cn, en], index) in sections"
          v-show="index < 4 || technical"
          :id="key"
          :key="key"
          class="blockitem"
        >
          <header class="row between">
            <h3>
              <small>{{ String(index + 1).padStart(2, "0") }}</small>{{
                t(cn, en)
              }}
            </h3>
            <button
              v-if="!locked && items(key).length"
              :aria-label="'Edit ' + key"
              class="ghost"
              @click="editing = editing === key ? '' : key"
            >
              <component :is="editing === key ? Check : Edit3" />{{
                editing === key ? t("完成", "Done") : t("編輯", "Edit")
              }}
            </button>
          </header>
          <p v-if="!items(key).length" class="muted">
            {{ t("目前無項目", "None outstanding") }}
          </p>
          <p v-if="key === 'summary' && !technical" class="muted">
            {{ result.objective?.content }}
          </p>
          <div v-for="x in items(key)" :key="x.id" class="item">
            <div class="row meta wrap">
              <b v-if="technical">{{ x.id }}</b><span
                :class="x.classification"
                >{{ s.tr(x.classification) }}</span
              ><b v-if="technical && x.fr_id"
                >{{ x.fr_id }} · {{ s.tr(x.category) }}</b
              ><b
                v-if="x.priority"
                :class="{ red: x.priority === 'Blocking' }"
                >{{
                  x.priority === "Blocking"
                    ? t("必要", "Required")
                    : x.priority === "Important"
                      ? t("重要", "Important")
                      : t("選填", "Optional")
                }}</b
              ><b v-if="x.review_status === 'edited'">{{
                t("人工修改", "Edited")
              }}</b>
            </div>
            <div v-if="key === 'priority'">
              <select v-if="editing === key" v-model="x.value">
                <option v-for="val in priorities.slice(0, 4)" :key="val">
                  {{ val }}
                </option></select
              ><Badge v-else :value="x.value" />
            </div>
            <template v-if="key === 'jira'"
              ><p>{{ s.jiraTarget(s.me?.jira, s.me?.project_key) }}</p>
              <template v-if="editing === key"
                ><input v-model="x.summary" maxlength="255" /><input
                  v-model="x.issue_type" /><input
                  :value="x.labels.join(', ')"
                  @change="updateLabels(x, $event)"
              /></template>
              <p v-else>
                {{ x.summary }} · {{ x.issue_type }} · {{ x.labels.join(", ") }}
              </p></template
            >
            <textarea
              v-if="editing === key"
              v-model="x.content"
              rows="3"
              :aria-label="x.id"
            />
            <p v-else>
              {{
                key === "criteria" && !technical
                  ? x.content
                      .replace(/^Given /i, t("當", "For "))
                      .replace(/ When /i, t("，", ", when "))
                      .replace(/ Then /i, t("，應", ", expect "))
                  : x.content
              }}
            </p>
            <template v-if="key === 'risks'"
              ><div
                v-for="k in [
                  'level',
                  'probability',
                  'impact',
                  'mitigation',
                  'owner',
                ]"
                v-show="
                  technical ||
                  editing === key ||
                  ['level', 'impact', 'mitigation'].includes(k)
                "
                :key="k"
                class="risk"
              >
                <b>{{ s.en ? k : riskLabels[k] }}</b><template
                  v-if="editing === key"
                  ><select
                    v-if="['level', 'probability', 'impact'].includes(k)"
                    v-model="x[k]"
                  >
                    <option
                      v-for="level in ['Low', 'Medium', 'High', 'Critical']"
                      :key="level"
                    >
                      {{ level }}
                    </option></select
                  ><input v-else v-model="x[k]" /></template
                ><span v-else>{{ x[k] }}</span>
              </div></template
            >
            <details>
              <summary>{{ t("原文引用", "Source reference") }}</summary>
              <p class="quote">{{ x.source_reference }}</p>
            </details>
            <template v-if="key === 'questions'">
              <textarea
                v-model="x.answer"
                :aria-label="'Answer ' + x.id"
                :disabled="locked"
                :placeholder="t('填寫客戶答覆…', 'Enter customer answer…')"
                rows="2"
              /><button
                v-if="
                  s.me?.demo && s.me?.ai === 'Mock' && sample && x.priority === 'Blocking' && !locked
                "
                class="link ghost"
                @click="x.answer = sample"
              >
                {{ t("套用建議答覆", "Use suggested answer") }}
              </button></template
            >
          </div>
          <button
            v-if="key === 'questions' && !locked && items(key).length"
            class="mt-3"
            :disabled="!!s.busy"
            @click="open('regenerate')"
          >
            <RefreshCw />{{ t("依答覆重新分析", "Regenerate with answers") }}
          </button>
          <template v-if="key === 'jira'"
            ><p class="muted">
              {{
                t(
                  "完整描述包含使用者故事、功能需求與驗收條件。",
                  "Includes the story, requirements and acceptance criteria.",
                )
              }}
            </p>
            <button
              v-if="s.canEdit"
              :disabled="dirty || !!s.busy"
              @click="open('jira')"
            >
              {{ t("查看完整預覽", "Full preview") }}
            </button></template
          >
        </div>
        <button
          class="expandBrief"
          :aria-expanded="technical"
          @click="technical = !technical"
        >
          {{
            technical
              ? t("收合技術分析", "Collapse technical analysis")
              : t(
                  "查看原文與完整技術分析",
                  "View source and full technical analysis",
                )
          }}
        </button>
      </section>
      <div v-else class="panel empty">
        <Sparkles />{{ t("尚未產生分析結果", "No analysis yet") }}
      </div>
    </div>
    <Modal v-if="modal" :title="name(modal)" @close="modal = ''">
      <template v-if="modal === 'history' && view"
        ><div class="row wrap">
          <button
            v-for="h in doc.history"
            :key="h.number"
            :class="{ primary: view.version === h.number }"
            @click="history(h.number)"
          >
            v{{ h.number }} · {{ s.tr(h.action) }}
          </button>
        </div>
        <p class="quote">{{ view.input.original }}</p>
        <p v-if="view.issue">
          {{ s.modeLabel(view.issue.mode) }} ·
          {{
            s.issueLabel(view.issue.key, view.issue.mode) || view.issue.status
          }}
        </p>
        <pre>{{ view.result || view.input }}</pre>
      </template>
      <pre v-else-if="modal === 'raw'">{{ doc.ai.raw }}</pre>
      <template v-else>
        <template v-if="modal === 'jira' && preview"
          ><p>
            <b
              >{{ s.jiraTarget(preview.jira, preview.project_key) }} ·
              {{ preview.issue_type }} · {{ preview.priority }}</b
            >
          </p>
          <h3>{{ preview.summary }}</h3>
          <pre>{{ preview.description }}</pre>
          <p class="muted">{{ preview.labels.join(", ") }}</p>
          <label v-if="preview.jira === 'Mock' && approved"
            >{{ t("模擬建單情境", "Simulated issue creation")
            }}<select v-model="scenario" aria-label="Scenario">
              <option
                v-for="[x, cn, en] in issueScenarios"
                :key="x"
                :value="x"
              >
                {{ t(cn, en) }}
              </option>
            </select></label
          >
          <p v-if="preview.jira === 'Live'" class="warn">
            {{
              t(
                "確認後將寫入真實 Jira 專案。",
                "Confirmation writes to your live Jira project.",
              )
            }}
          </p></template
        >
        <template v-else-if="modal === 'original'"
          ><Fields v-model="original" />
          <p class="warn">
            {{
              t(
                "修改後將回到草稿並需重新核准。",
                "Changes reset approval and return this request to Draft.",
              )
            }}
          </p></template
        >
        <p v-else-if="modal === 'regenerate' && s.me?.owner_bedrock">
          {{ s.inferenceNotice }}
        </p>
        <p v-else-if="modal === 'regenerate'">
          {{
            t(
              "保存目前版本和答覆後，重新產生草稿並重新審核。",
              "Save current edits and answers, then regenerate a draft for review.",
            )
          }}
        </p>
        <p v-else-if="modal === 'absent' && doc.issue?.mode === 'Mock'" class="warn">
          {{ t("確認工作區內沒有這張工單後，即可手動重試。不會送至 Jira。", "Confirm no local issue exists to allow a retry. Nothing is sent to Jira.") }}
        </p>
        <p v-else-if="modal === 'absent'" class="warn">
          {{
            t(
              "請確認已人工檢查遠端且無此議題。此操作只開放手動重試。",
              "Confirm you checked Jira and found no issue. This enables manual retry only.",
            )
          }}
        </p>
        <p v-else>
          {{ t("確認執行", "Confirm") }}「{{ name(modal) }}」 ·
          {{ numberId(doc.number) }} v{{ doc.version }}?
        </p>
        <div class="actions">
          <button @click="modal = ''">{{ t("取消", "Cancel") }}</button><button
            v-if="modal !== 'jira' || approved"
            class="primary"
            :disabled="!!s.busy || (modal === 'original' && !valid(original))"
            @click="action(modal)"
          >
            {{ t("確認", "Confirm") }}
          </button>
        </div>
      </template></Modal
    >
  </div>
  <div v-else class="empty">
    {{ s.error || t("載入中…", "Loading…")
    }}<button v-if="s.error" @click="load">{{ t("重試", "Retry") }}</button>
  </div>
</template>
