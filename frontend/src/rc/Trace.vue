<script setup lang="ts">
import BedrockAdvice from "../focus/BedrockAdvice.vue";
import { ref, computed } from "vue";
import { useStore, type Data, numberId } from "../store";
import { useRc, download, pct, label } from "./shared";
import Grid from "./Grid.vue";
const { page, url, data: d, rid, query, fetchData, target, run } = useRc(),
  s = useStore(),
  { t } = s,
  filter = ref(""),
  selected = ref<Data>(),
  verify = ref<string[]>([]);
const tr = (v: string) => label(v, s.en);
const rows = computed(() =>
  (d.value.rows || [])
    .filter((x: Data) => !filter.value || x.gaps.includes(filter.value))
    .map((x: Data) => ({
      ...x,
      request: numberId(x.number) + " · v" + x.version,
      test: Object.values(x.results).map((y) => tr(String(y))),
      gap: x.gaps.map((v: string) =>
        v === "uat" ? t("缺驗收", "Missing UAT") : tr(v),
      ),
      rate: pct(x.coverage.value),
    })),
);
</script>
<template>
  <template v-if="page === 'trace'">
    <div class="metrics">
      <div v-for="(x, k) in d.metrics" :key="k">
        {{ tr(String(k)) }}<b>{{ pct(x.value) }}</b
        ><small>{{ x.numerator }} / {{ x.denominator }}</small>
      </div>
    </div>
    <div class="row">
      <select
        v-if="rid"
        v-model="query.vid"
        aria-label="RTM version"
        @change="
          selected = undefined;
          fetchData();
        "
      >
        <option :value="undefined">
          {{ t("最新版本", "Latest version") }}
        </option>
        <option v-for="v in d.versions?.slice(1)" :value="v.id" :key="v.id">
          v{{ v.number }}
        </option>
      </select>
      <select aria-label="Gap" v-model="filter">
        <option value="">{{ t("所有缺口", "All gaps") }}</option>
        <option
          v-for="x in [
            'unlinked_jira',
            'jira_incomplete',
            'sync_error',
            'missing_code',
            'missing_case',
            'missing_criteria',
            'stale',
            'incomplete',
            'failed',
            'sit',
            'uat',
            'revalidate',
            'closed_without_evidence',
            'report_failed',
            'ci_failed',
            'ci_unverified',
            'ci_expired',
            'ci_policy',
            'github_stale',
            'jira_stale',
            'github_sync_error',
            'defect',
          ]"
          :key="x"
          :value="x"
        >
          {{ x === "uat" ? t("缺驗收", "Missing UAT") : tr(x) }}
        </option></select
      ><span class="sub stretch">{{
        t(
          "依所選版本計算，點擊需求編號或缺口查看證據。",
          "Selected versions. Open a request or gap for evidence.",
        )
      }}</span>
      <button
        v-for="fmt in ['csv', 'xlsx']"
        :key="fmt"
        @click="download(url + '&fmt=' + fmt, 'RTM.' + fmt)"
      >
        {{ fmt.toUpperCase() }}
      </button>
    </div>
    <section v-if="selected" class="panel col">
      <div class="row between">
        <RouterLink :to="'/requirements/' + selected.rid"
          >{{ selected.request }} · {{ selected.title }}</RouterLink
        ><button @click="selected = undefined">{{ t("關閉", "Close") }}</button>
      </div>
      <p>{{ selected.criterion }}</p>
      <p>{{ t("缺口", "Gaps") }} · {{ selected.gap.join(" · ") || "—" }}</p>
      <p>
        {{ s.issueLabel(selected.jira) || "—" }} ·
        {{ selected.jira_status || "—" }} · CI
        {{ selected.ci.join(" · ") || "—" }}
      </p>
      <p>{{ selected.cases.join(" · ") }}</p>
      <p class="path">SHA {{ selected.commits.join(" · ") || "—" }}</p>
      <p>
        {{ t("執行證據", "Executions") }} ·
        {{ selected.executions.join(" · ") || "—" }} · Release
        {{ selected.releases.join(" · ") || "—" }}
      </p>
      <RouterLink :to="'/tests?rid=' + selected.rid"
        >{{ t("管理案例", "Manage cases") }} →</RouterLink
      >
    </section>
    <Grid
      :rows="rows"
      :cols="{
        request: t('需求', 'Request'),
        fr: 'FR',
        ac: 'AC',
        jira: 'Jira',
        prs: 'PR',
        cases: t('案例', 'Cases'),
        test: t('結果', 'Result'),
        sit: 'SIT',
        uat: 'UAT',
        rate: t('涵蓋', 'Coverage'),
        gap: t('缺口', 'Gaps'),
        owner: t('負責人', 'Owner'),
      }"
    >
      <template #cell-request="{ row }"
        ><button class="ghost link" @click="selected = row">
          {{ row.request }} ↗
        </button></template
      >
      <template #cell-gap="{ row }"
        ><button
          class="tag"
          :class="row.gaps.length ? 'med' : 'good'"
          @click="selected = row"
        >
          {{ row.gaps.length }} {{ t("項", "gaps") }}
        </button></template
      ></Grid
    >
  </template>
  <template v-else>
    <div class="row">
      <select
        v-model="query.previous"
        aria-label="Baseline"
        @change="
          verify = [];
          fetchData();
        "
      >
        <option :value="undefined">
          {{ t("前一版本", "Previous version") }}
        </option>
        <option v-for="x in d.versions?.slice(1)" :key="x.id" :value="x.id">
          v{{ x.number }}
        </option></select
      ><b>v{{ d.from_version || "—" }} → v{{ d.version }}</b
      ><span class="stretch" /><RouterLink :to="'/knowledge'"
        >{{
          t("匯入規格或程式證據", "Import technical evidence")
        }}
        ↗</RouterLink
      >
    </div>
    <BedrockAdvice
      :request="{
        kind: 'impact',
        rid,
        vid: target.version_id,
        previous: query.previous || null,
      }"
      :label="
        t('用 Bedrock 分析版本差異', 'Assess version changes with Bedrock')
      "
    />
    <details class="panel">
      <summary>
        {{ t("版本差異", "Version changes") }} · {{ d.changes?.length }}
      </summary>
      <div v-for="(x, i) in d.changes" :key="i" class="listRow">
        <b>{{ x.change }}</b>
        <div class="stretch">
          <pre class="red" v-for="v in x.before" :key="v">− {{ v }}</pre>
          <pre v-for="v in x.after" :key="v">+ {{ v }}</pre>
        </div>
      </div>
    </details>
    <div class="row" v-if="d.related?.length">
      {{ t("相似需求", "Similar requests")
      }}<RouterLink v-for="x in d.related" :key="x.id" :to="x.url">{{
        x.title
      }}</RouterLink>
    </div>
    <p class="answer">
      {{
        t(
          "本機規則與靜態解析。關聯檔案僅為影響線索，缺少證據的欄位保留待確認。",
          "Local rules and static analysis. File matches are leads. Missing evidence stays unknown.",
        )
      }}
    </p>
    <div class="cards">
      <section class="panel" v-for="x in d.dimensions" :key="x.dimension">
        <div class="row between w-full">
          <h2>{{ tr(x.dimension) }}</h2>
          <span class="tag" :class="{ bad: x.level === 'High' }">{{
            tr(x.level)
          }}</span>
        </div>
        <b
          >{{ tr(x.classification) }} · {{ t("信心", "Confidence") }}
          {{ tr(x.confidence) }}</b
        >
        <template
          v-for="item in x.components.slice(0, 4)"
          :key="item.source + item.component"
          ><a :href="item.source" target="_blank" rel="noopener"
            >{{ item.component }} ↗</a
          ><small>{{ tr(item.reason) }} · {{ item.evidence }}</small></template
        >
        <p v-if="!x.components.length" class="sub">
          {{ t("無足夠的可見證據", "Insufficient accessible evidence") }}
        </p>
        <p>
          {{ t("建議", "Proposed") }} · {{ tr(x.action) }}<br />{{
            t("負責人", "Owner")
          }}
          · {{ x.owner || tr("Unknown") }}
        </p>
        <label class="tick"
          ><input
            v-if="s.canEdit && x.components.length"
            type="checkbox"
            v-model="verify"
            :value="x.dimension"
          />{{ t("核對", "Verification") }} · {{ tr(x.verification) }}</label
        >
      </section>
    </div>
    <button
      class="primary"
      v-if="s.canEdit"
      :disabled="!verify.length || !rid"
      @click="
        run('/impact/verify', {
          ...target,
          previous: d.previous_id,
          dimensions: [
            ...verify,
            ...d.dimensions
              .filter((x: Data) => x.verification === 'Confirmed')
              .map((x: Data) => x.dimension),
          ],
        })
      "
    >
      {{ t("確認已核對的證據", "Verify selected evidence") }}
    </button>
  </template>
</template>
