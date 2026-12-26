<script setup lang="ts">
import BedrockAdvice from "../focus/BedrockAdvice.vue";
import { ref, computed, reactive } from "vue";
import { useStore, type Data } from "../store";
import { useRc, label, pct } from "./shared";
import { stamp } from "../delivery";
import { readinessChecks, readinessLink, releaseLabel } from "../focus/brief";
import Grid from "./Grid.vue";
const { data: d, page, run, target, rid } = useRc(),
  s = useStore(),
  { t } = s;
const phase = page.toUpperCase(),
  eligible = s.me?.role !== "Viewer";
const checked = ref<string[]>([]),
  draft = reactive({
    name: "Release validation",
    suite: "Regression",
    environment: "QA",
    generate: true,
    title: "",
    steps: "",
    expected: "",
    preconditions: "",
    criteria: [] as string[],
  }),
  selected = ref(""),
  evidence = ref(""),
  actual = ref(""),
  environment = ref("QA"),
  status = ref("Passed"),
  sha = ref(""),
  release = ref(""),
  accept = ref(false),
  decision = ref("Passed"),
  reason = ref("");
const tr = (k: string) => label(k, s.en);
const cases = computed<Data[]>(() => d.value.cases || []),
  item = computed(() => cases.value.find((x) => x.id === selected.value));
const blockedCount = computed(() => {
  const results = Object.assign(
    {},
    ...(d.value.criteria ?? []).map((row: Data) => row.results),
  );
  return Object.values(results).filter((status) => status === "Blocked").length;
});
const nextCheck = computed(() => {
  if (!["SIT", "UAT"].includes(phase) || decision.value !== "Passed") return;
  const missing: string[] = d.value.pass_blockers?.[phase] ?? [];
  if (!missing.length) return;
  const request = "/requirements/" + rid.value;
  const link = (name: string) => "/" + name + "?rid=" + rid.value;
  if (missing.includes("missing_criteria"))
    return [t("先補齊驗收條件", "Add acceptance criteria first"), request];
  if (missing.includes("defect"))
    return [t("先處理未結缺陷", "Resolve open defects first"), link("defects")];
  if (missing.some((k) => k.startsWith("ci_") || k === "report_failed"))
    return [
      t("先確認建置和測試結果", "Check the build and test results first"),
      link("ci"),
    ];
  if (missing.some((k) => k.startsWith("github_")))
    return [
      t("先核對 GitHub 同步狀態", "Check GitHub sync first"),
      link("github"),
    ];
  if (missing.includes("jira_stale"))
    return [t("先更新 Jira 進度", "Refresh Jira progress first"), request];
  if (
    missing.some((k) =>
      ["missing_case", "failed", "stale", "incomplete"].includes(k),
    )
  )
    return [
      t("先補齊測試案例與執行結果", "Complete the test cases and runs first"),
      link("tests"),
    ];
  if (missing.includes("sit"))
    return [
      t("先完成整合測試簽核", "Complete SIT sign-off first"),
      link("sit"),
    ];
  if (missing.includes("acceptance_pending"))
    return [
      t("先逐項確認驗收條件", "Check each acceptance criterion first"),
      request,
    ];
  return [t("查看尚未完成的驗證", "Review remaining checks"), link("trace")];
});
const sign = async () => {
  if (nextCheck.value) return;
  const x = await run("/quality/sign", {
    ...target.value,
    phase,
    status: decision.value,
    reason: reason.value,
    comment: actual.value,
    evidence: evidence.value,
    confirm: accept.value,
  });
  if (x) {
    actual.value = evidence.value = reason.value = "";
    accept.value = false;
  }
};
async function execute() {
  const x = await run("/quality/run", {
    ...target.value,
    case_id: selected.value,
    status: status.value,
    evidence: evidence.value,
    actual: actual.value,
    environment: environment.value,
    sha: sha.value || null,
  });
  if (x) {
    actual.value = evidence.value = "";
  }
}
async function generate() {
  const { name, suite, environment, generate, criteria } = draft;
  const x = await run("/quality/plans", {
    ...target.value,
    ...(generate ? { name, suite, environment, generate, criteria } : draft),
  });
  if (x) checked.value = x.created;
}
async function confirm() {
  const x = await run("/quality/confirm", {
    ...target.value,
    ids: checked.value,
    confirm: true,
  });
  if (x) checked.value = [];
}
const readiness = computed(() =>
  readinessChecks(d.value.readiness, s.en).filter((x) => !x.ready),
);
</script>
<template>
  <div class="jump row">
    <RouterLink
      v-for="[k, cn, en] in [
        ['tests', '測試管理', 'Cases'],
        ['sit', '整合測試', 'SIT'],
        ['uat', '使用者驗收', 'UAT'],
        ['defects', '缺陷', 'Defects'],
        ['trace', '追溯矩陣', 'Traceability'],
      ]"
      :key="k"
      :to="'/' + k + '?rid=' + rid"
      >{{ t(cn, en) }}</RouterLink
    >
  </div>
  <div v-if="s.canEdit && nextCheck" role="status" class="answer nextCheck">
    {{ t("暫時無法簽核通過。", "Sign-off is pending.") }}
    <RouterLink class="link" :to="nextCheck[1]"
      >{{ nextCheck[0] }} →</RouterLink
    >
  </div>
  <div class="metrics" v-if="d.criteria">
    <div>
      {{ t("驗收條件覆蓋", "AC coverage")
      }}<b>{{ pct(d.metrics.acceptance.value) }}</b>
    </div>
    <div>
      {{ t("已通過／已確認案例", "Passed / confirmed cases") }}
      <b
        >{{ d.metrics.pass.numerator }} /
        {{ d.metrics.execution.denominator }}</b
      >
      <span v-if="blockedCount"
        >{{ t("受阻", "Blocked") }} {{ blockedCount }}</span
      >
    </div>
    <div>
      SIT<b>{{ tr(d.criteria[0].sit) }}</b>
    </div>
    <div>
      UAT<b>{{ tr(d.criteria[0].uat) }}</b>
    </div>
    <div>
      {{ t("發版準備", "Release readiness")
      }}<b>{{ releaseLabel(d.readiness?.state, s.en) }}</b>
    </div>
  </div>
  <template v-if="page === 'tests'">
    <form class="panel col" v-if="eligible" @submit.prevent="generate">
      <h2>{{ t("依驗收條件建立案例", "Cases from acceptance criteria") }}</h2>
      <div class="row">
        <label class="stretch"
          >{{ t("測試計畫", "Test plan")
          }}<input v-model="draft.name" required /></label
        ><label
          >{{ t("套件", "Suite")
          }}<input v-model="draft.suite" required /></label
        ><label
          >{{ t("環境", "Environment")
          }}<input v-model="draft.environment" required
        /></label>
      </div>
      <details>
        <summary>
          {{
            t(
              "選擇 AC，產生草稿時預設全部",
              "Choose criteria, drafts default to all",
            )
          }}
          · {{ draft.criteria.length }}
        </summary>
        <label class="tick listRow" v-for="x in d.criteria" :key="x.ac_id"
          ><input
            type="checkbox"
            :disabled="!x.ac_id"
            v-model="draft.criteria"
            :value="x.ac_id"
          />{{ x.fr }} · {{ x.ac }} {{ x.criterion }}</label
        >
      </details>
      <label class="tick"
        ><input type="checkbox" v-model="draft.generate" />{{
          t(
            "本機 AI 規則草稿，涵蓋六類測試",
            "Local AI templates for six test categories",
          )
        }}</label
      >
      <BedrockAdvice
        :request="{
          kind: 'tests',
          rid,
          vid: target.version_id,
          criteria: draft.criteria,
        }"
        :disabled="!draft.criteria.length || draft.criteria.length > 20"
        :label="
          t(
            '選取 1 至 20 項條件，用 Bedrock 撰寫案例',
            'Select 1–20 criteria to draft a case with Bedrock',
          )
        "
        :apply-label="t('帶入測試草稿', 'Use test draft')"
        @apply="Object.assign(draft, $event, { generate: false })"
      />
      <template v-if="!draft.generate"
        ><label
          >{{ t("標題", "Title")
          }}<input v-model="draft.title" required /></label
        ><label
          >{{ t("前置條件", "Preconditions")
          }}<input v-model="draft.preconditions" required /></label
        ><label
          >{{ t("步驟", "Steps")
          }}<textarea v-model="draft.steps" required /></label
        ><label
          >{{ t("預期結果", "Expected")
          }}<textarea v-model="draft.expected" required /></label
      ></template>
      <button
        class="primary"
        :disabled="
          !d.criteria?.[0]?.ac_id || (!draft.generate && !draft.criteria.length)
        "
      >
        {{
          draft.generate
            ? t("產生測試草稿", "Generate drafts")
            : t("建立案例草稿", "Create case draft")
        }}</button><small v-if="!d.criteria?.[0]?.ac_id">{{
        t("請先完成需求分析", "Analyze the request first")
      }}</small>
    </form>
    <section class="panel col">
      <div class="row between">
        <h2>{{ t("測試案例", "Test cases") }} · {{ cases.length }}</h2>
        <div class="row" v-if="s.canEdit">
          <button
            @click="
              checked = cases.filter((x) => !x.confirmed_by).map((x) => x.id)
            "
          >
            {{ t("選取所有草稿", "Select all drafts") }}</button><button
            :disabled="!checked.length"
            @click="confirm"
          >
            {{ t("確認納入計畫", "Confirm cases") }} ({{ checked.length }})
          </button>
        </div>
      </div>
      <p class="sub" v-for="p in d.plans" :key="p.id">
        {{ p.name }} / {{ p.suite }} · {{ p.environment }}
      </p>
      <p class="empty" v-if="!cases.length">
        {{ t("尚無測試案例", "No test cases yet") }}
      </p>
      <article class="listRow" v-for="x in cases" :key="x.id">
        <input
          v-if="!x.confirmed_by && s.canEdit"
          type="checkbox"
          :aria-label="x.title"
          v-model="checked"
          :value="x.id"
        />
        <details class="stretch">
          <summary>{{ x.title }}</summary>
          <p class="path">
            TC-{{ x.id.slice(0, 8) }} · {{ s.enumLabel(x.category) }}
          </p>
          <p>{{ x.preconditions }}</p>
          <p>{{ x.steps }}</p>
          <p class="soft">{{ x.expected }}</p>
          <p v-for="y in x.history" :key="y.id">
            {{ stamp(y.created_at) }} · {{ y.tester }} · {{ y.environment }} ·
            {{ s.enumLabel(y.status) }} · {{ y.actual }} · {{ y.evidence }}
          </p>
        </details>
        <span class="tag">{{
          x.confirmed_by
            ? tr(x.history[0]?.status || "Not Started")
            : t("草稿", "Draft")
        }}</span><button
          v-if="x.confirmed_by && eligible"
          @click="selected = x.id"
        >
          {{ t("執行", "Run") }}
        </button>
      </article>
    </section>
    <form class="panel col" v-if="item" @submit.prevent="execute">
      <h2>{{ item.title }}</h2>
      <div class="row">
        <select aria-label="Test status" v-model="status">
          <option
            v-for="v in [
              'Not Started',
              'In Progress',
              'Passed',
              'Failed',
              'Blocked',
              'Skipped',
              'Retest Required',
            ]"
            :key="v"
            :value="v"
          >
            {{ s.enumLabel(v) }}
          </option></select
        ><input
          aria-label="Environment"
          v-model="environment"
          required
        /><select aria-label="Commit" v-model="sha">
          <option value="">
            {{ t("自動選擇唯一提交", "Auto-select single commit") }}
          </option>
          <option v-for="v in d.criteria[0].commits" :key="v">{{ v }}</option>
        </select>
      </div>
      <label
        >{{ t("實際結果", "Actual result")
        }}<textarea v-model="actual" required /></label
      ><label
        >{{ t("證據", "Evidence") }}<input v-model="evidence" required /></label
      ><button class="primary">{{ t("記錄執行", "Record execution") }}</button>
    </form>
  </template>
  <template v-else-if="page === 'defects'">
    <p class="answer">
      {{
        t(
          "失敗會自動開立缺陷。工程修正後要求複測，原案例再次通過才能結案。",
          "After a fix, request a retest. The same case must pass before closure.",
        )
      }}
    </p>
    <Grid
      :rows="d.defects || []"
      :cols="{
        title: t('缺陷', 'Defect'),
        owner: t('負責人', 'Owner'),
        state: t('狀態', 'Status'),
        case_id: 'TC',
        retest_id: t('複測', 'Retest'),
      }"
      ><template #default="{ row }"
        ><button
          v-if="eligible && row.state === 'Open'"
          @click="run('/quality/defects/' + row.id + '/retest', target)"
        >
          {{ t("要求複測", "Request retest") }}
        </button></template
      ></Grid
    >
  </template>
  <template v-else>
    <p class="answer">
      {{
        t(
          "工單完成後仍需 PM 或管理員簽核。退回時請說明原因。",
          "Jira and CI do not sign off. Only PM or Admin may sign. Rejection requires a reason.",
        )
      }}
    </p>
    <div class="pair">
      <section class="panel">
        <h2>{{ t("發版缺口", "Release gaps") }}</h2>
        <div class="row">
          <RouterLink
            class="tag med"
            v-for="x in readiness"
            :key="x.key"
            :to="readinessLink(x, d.readiness.project)"
            >{{ x.detail }} →</RouterLink
          >
        </div>
        <p>
          {{ t("已記錄版本", "Releases") }} ·
          {{ d.criteria?.[0]?.releases?.join(", ") || "—" }}
        </p>
        <form
          v-if="d.ready && s.canEdit"
          class="col"
          @submit.prevent="
            run('/quality/release', { ...target, name: release, confirm: true })
          "
        >
          <input
            aria-label="Release"
            v-model="release"
            required
            placeholder="v1.0"
          /><button>{{ t("確認記錄發版", "Confirm release record") }}</button>
        </form>
      </section>
      <form v-if="s.canEdit" @submit.prevent="sign" class="panel col">
        <h2>{{ phase }} · {{ s.me?.name }} · v{{ d.version }}</h2>
        <select v-model="decision" aria-label="Decision">
          <option value="Passed">{{ t("通過", "Passed") }}</option>
          <option value="Rejected">{{ t("退回", "Rejected") }}</option>
        </select>
        <label
          >{{ t("意見", "Comment")
          }}<textarea v-model="actual" required /></label
        ><label v-if="decision === 'Rejected'"
          >{{ t("退回原因", "Reason")
          }}<input v-model="reason" required /></label
        ><label
          >{{ t("證據", "Evidence")
          }}<input v-model="evidence" required /></label
        ><label class="tick"
          ><input type="checkbox" required v-model="accept" />{{
            t(
              "本人已核對此版本及驗收證據",
              "I reviewed this version and evidence",
            )
          }}</label
        ><button class="primary" :disabled="!accept || !!nextCheck">
          {{ t("簽核", "Sign off") }} {{ phase }}
        </button>
      </form>
    </div>
    <Grid
      :rows="d.decisions || []"
      local-date="created_at"
      :cols="{
        phase: t('階段', 'Phase'),
        signer: t('驗收人', 'Signer'),
        status: t('決策', 'Result'),
        comment: t('意見', 'Comment'),
        reason: t('原因', 'Reason'),
        evidence: t('證據', 'Evidence'),
        created_at: t('本機時間', 'Local time'),
      }"
  /></template>
</template>
