<script setup lang="ts">
import BedrockAdvice from "../focus/BedrockAdvice.vue";
import { computed, ref } from "vue";
import { useStore, type Data } from "../store";
import { stamp } from "../delivery";
import Modal from "../Modal.vue";
const navigator = window.navigator;
const props = defineProps<{ expanded: boolean; doc: Data; dirty: boolean }>(),
  emit = defineEmits(["updated"]),
  s = useStore(),
  { t } = s,
  open = ref(""),
  result = ref<Data>(),
  proposal = ref(""),
  choice = ref("phase"),
  reason = ref(""),
  apply = ref(false),
  draft = ref(""),
  error = ref("");
const options = computed(() => [
  [
    "phase",
    t("分階段上線", "Phase delivery"),
    t("保留首批交期", "Protect first delivery"),
    t("兩階段行為可能不一致", "Inconsistent behavior"),
    t("功能可拆分", "Separable scope"),
    t("客戶和工程主管", "Customer and engineering lead"),
  ],
  [
    "scope",
    t("調整交付範圍", "Change scope"),
    t("聚焦必要成果", "Prioritize essentials"),
    t("移除項目可能影響使用", "Omissions affect adoption"),
    t("接受新的驗收範圍", "Agreed criteria"),
    t("客戶與產品負責人", "Customer and product owner"),
  ],
  [
    "plan",
    t("重排資源與時程", "Replan resources"),
    t("保留完整需求", "Preserve scope"),
    t("交付日可能改變", "Deadline may move"),
    t("先盤點工時和依賴", "Estimates and dependencies"),
    t("專案贊助人與工程主管", "Sponsor and engineering lead"),
  ],
]);
const risks = computed<Record<string, string>>(() => ({
  access: t(
    "權限範圍可能改變，重測未授權、跨部門存取。",
    "Recheck unauthorized and cross-department access.",
  ),
  time: t(
    "確認時區與起算點，重測到期前後。",
    "Confirm the time zone and test both sides of expiry.",
  ),
  integration: t(
    "請介接雙方確認資料格式及失敗處理。",
    "Verify contracts and failure handling.",
  ),
  scope: t(
    "影響範圍待確認，與客戶逐條檢視驗收條件。",
    "Confirm scope and revisit acceptance criteria.",
  ),
}));
const path = "/changes/" + props.doc.id;
const records = ref<Data[]>([]);
async function history() {
  try {
    records.value = await s.api(path);
  } catch {
    error.value = s.error;
  }
}
async function analyze() {
  error.value = "";
  try {
    result.value = await s.api(path, "POST", {
      proposal: proposal.value,
      revision: props.doc.revision,
    });
  } catch {
    error.value = s.error;
  }
}
async function save() {
  try {
    await s.api(path + "/decision", "POST", {
      proposal: proposal.value,
      revision: props.doc.revision,
      option: choice.value,
      reason: reason.value,
      apply: apply.value,
    });
    open.value = "";
    emit("updated");
    s.success(t("決策已記錄", "Decision recorded"));
  } catch {
    error.value = s.error;
  }
}
function follow() {
  const questions = props.doc.result.questions.filter(
    (x: Data) => !x.answer?.trim(),
  );
  const en: Record<string, string> = {
    "Q-1": props.doc.input.original.includes("報表")
      ? "May acting managers download reports? Which departments and time limits apply?"
      : "Who should be allowed to perform this action, within what scope, and how should we confirm success?",
    "Q-2": "Who handles exceptions and failed attempts?",
    "Q-3": "Do you have a preferred interface?",
    "Q-4": "What delivery criteria and dates are agreed?",
    "Q-5": "Which conflicting permission rule should take priority?",
  };
  draft.value = [
    "您好，",
    "想請您協助確認「" + props.doc.input.title + "」的以下事項。",
    ...questions.map((x: Data, i: number) => i + 1 + ". " + x.content),
    "謝謝！",
    "",
    "Hello,",
    "Could you please clarify the following points for " +
      props.doc.input.title +
      "?",
    ...questions.map(
      (x: Data, i: number) =>
        i +
        1 +
        ". " +
        (props.doc.ai?.provider === "Mock" && en[x.id]
          ? en[x.id] + " (" + x.content + ")"
          : "Could you clarify this point? " + x.content),
    ),
    "Thank you.",
  ].join("\n");
  open.value = "follow";
}
</script>
<template>
  <button
    v-if="expanded"
    :disabled="dirty"
    @click="
      open = 'change';
      history();
      result = undefined;
      error = '';
      apply = false;
      reason = '';
    "
  >
    {{ t("分析需求變更", "Analyze change") }}
  </button>
  <button
    v-if="doc.result?.questions?.some((q: Data) => !q.answer)"
    @click="follow"
  >
    {{ t("產生客戶追問", "Draft follow-up") }}
  </button>
  <Modal
    v-if="open === 'follow'"
    :title="t('客戶追問草稿', 'Follow-up draft')"
    @close="open = ''"
  >
    <BedrockAdvice
      :request="{ kind: 'followup', rid: doc.id }"
      :disabled="dirty"
      :label="t('用 Bedrock 撰寫追問信', 'Draft with Bedrock')"
      :apply-label="t('取代追問草稿', 'Replace follow-up')"
      @apply="draft = $event.text"
    />
    <textarea rows="13" v-model="draft" aria-label="Follow-up draft" /><button
      @click="
        navigator.clipboard
          .writeText(draft)
          .then(() => s.success(t('已複製', 'Copied')))
          .catch(() => (error = t('請手動複製', 'Copy manually')))
      "
    >
      {{ t("複製草稿", "Copy draft") }}</button
    >{{ error }}
  </Modal>
  <Modal
    v-if="open === 'change'"
    class="changePane"
    :title="t('分析需求變更', 'Analyze change')"
    @close="open = ''"
  >
    <div class="col">
      <details v-if="records.length">
        <summary>
          {{ t("已保存的決策", "Saved decisions") }} · {{ records.length }}
        </summary>
        <p v-for="x in records" :key="x.id">
          v{{ x.version }} · {{ x.actor }} · {{ stamp(x.created_at) }} ·
          {{ options.find((a) => a[0] === x.option)?.[1] }} · {{ x.proposal }} ·
          {{ x.reason }}
        </p>
      </details>
      <label
        >{{ t("客戶新增的修改內容", "Customer change")
        }}<textarea
          rows="3"
          maxlength="6000"
          v-model="proposal"
          @input="result = undefined"
        />
      </label>
      <button
        v-if="s.me?.demo && doc.input.title === '跨國企業報表權限管理'"
        @click="
          proposal = '代理主管也能下載，但權限只有七天。';
          result = undefined;
        "
      >
        {{ t("帶入七天代理情境", "Use seven-day delegation") }}
      </button>
      <BedrockAdvice
        :request="{ kind: 'impact', rid: doc.id, proposal: proposal.trim() }"
        :disabled="!proposal.trim() || dirty"
        :label="t('用 Bedrock 分析變更影響', 'Assess changes with Bedrock')"
      />
      <button
        class="primary"
        @click="analyze"
        :disabled="!!s.busy || !proposal.trim()"
      >
        {{ t("比較影響", "Compare impact") }}
      </button>
      <p v-if="error" class="warn">{{ error }}</p>
      <template v-if="result">
        <h3>{{ t("修改了什麼？", "What changed?") }}</h3>
        <small>{{
          t("已確認事實 · 需求版本", "Facts · Request versions")
        }}</small>
        <p>
          {{ t("原核准版本", "Approved") }}
          {{
            result.approved
              ? "v" + result.approved + " · " + result.original
              : t("尚未核准", "None")
          }}
        </p>
        <p>v{{ result.latest }} · {{ result.current }}</p>
        <p class="hint">+ {{ result.proposal }}</p>
        <h3>{{ t("影響哪些工作？", "Work to review") }}</h3>
        <p>
          {{ result.owner }} ·
          {{ s.issueLabel(result.jira) || t("尚無工單", "No ticket") }} ·
          {{ result.schedule || t("交期待確認", "Date unknown") }}
        </p>
        <RouterLink
          v-for="w in result.work"
          :key="w.id"
          :to="'/tasks?task=' + w.id"
          >{{ w.title }} · {{ w.owner }} · {{ w.due || "—" }} ·
          {{ t("前置工作", "Prerequisites") }}
          {{ w.requires.length }}</RouterLink
        >
        <RouterLink :to="'/github?rid=' + doc.id"
          >GitHub · {{ result.prs.length }} PR ·
          {{ result.commits.length }} commits</RouterLink
        >
        <details>
          <summary>
            {{
              t(
                "需複核的驗收條件及相關需求",
                "Recheck criteria and related requests",
              )
            }}
          </summary>
          <p v-for="(text, key) in result.checks" :key="key">
            {{ key }} · {{ text }}
          </p>
          <RouterLink
            v-for="item in result.related"
            :key="item.id"
            :to="item.url"
            >{{ t("文字相似，關聯待確認", "Possible match") }} ·
            {{ item.title }}</RouterLink
          >
        </details>
        <h3>{{ t("可能造成什麼風險？", "Possible risks") }}</h3>
        <small>{{
          t(
            "規則推論 · 依據客戶修改內容，待負責人確認",
            "Inferred from proposed wording. Confirm with the owner.",
          )
        }}</small>
        <p v-for="signal in result.signals" :key="signal">
          {{ risks[signal] }}
        </p>
        <details>
          <summary>{{ t("技術分析與原始依據", "Technical evidence") }}</summary>
          <div v-for="d in result.dimensions" :key="d.dimension">
            <strong>{{ d.dimension }}</strong> ·
            {{ d.components.length ? s.tr(d.level) : t("待確認", "Unknown") }}
            <p v-for="(c, i) in d.components" :key="i">
              <a :href="c.source" target="_blank" rel="noopener">{{
                c.component
              }}</a>
              · {{ c.evidence }}
            </p>
          </div>
        </details>
        <h3>{{ t("建議如何處理？", "Decision options") }}</h3>
        <label
          v-for="[key, title, benefit, risk, pre, who] of options"
          :key="key"
          ><span
            ><input type="radio" v-model="choice" :value="key" />{{
              title
            }}</span
          >
          <small
            >{{ t("優點", "Benefit") }} · {{ benefit }}　{{
              t("風險", "Risk")
            }}
            · {{ risk }}</small
          >
          <small
            >{{ t("前提", "Requires") }} · {{ pre }}　{{
              t("確認人", "Confirm with")
            }}
            · {{ who }}</small
          ></label
        >
        <template v-if="s.canEdit"
          ><label
            >{{ t("決策理由", "Decision rationale")
            }}<textarea v-model="reason" rows="2" maxlength="6000" />
          </label>
          <label
            ><span
              ><input type="checkbox" v-model="apply" />{{
                t(
                  "一併將補充內容加入新草稿，需重新分析、核准及驗收",
                  "Also append to a new draft for analysis, approval and retesting",
                )
              }}</span
            ></label
          >
          <button
            class="primary"
            :disabled="!!s.busy || !reason.trim()"
            @click="save"
          >
            {{
              apply
                ? t("保存並建立新版本", "Save & revise")
                : t("保存決策", "Save decision")
            }}
          </button></template
        >
        <p v-for="x of result.history" :key="x.id">
          v{{ x.version }} · {{ x.actor }} ·
          {{ options.find((a) => a[0] === x.option)?.[1] }} · {{ x.proposal }} ·
          {{ x.reason }}
        </p>
      </template>
    </div></Modal
  >
</template>
<style>
dialog.changePane {
  width: min(660px, 96vw);
  overflow-wrap: anywhere;
}
.changePane h3 {
  margin-top: 14px;
}
.changePane small {
  white-space: normal;
}
</style>
