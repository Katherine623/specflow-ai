<script setup lang="ts">
import { computed, ref } from "vue";
import { useStore, numberId, type Data } from "../store";
import { stamp } from "../delivery";
import { useRc, label, pct, asText } from "./shared";
import Grid from "./Grid.vue";
import { useRoute } from "vue-router";
const route = useRoute();
import Chart from "../Chart.vue";
const { page, r, rid, data: d, run, target, query, fetchData } = useRc(),
  s = useStore(),
  { t } = s;
const name = ref(s.me?.demo ? "meridian/reports" : ""),
  mode = ref(s.me?.demo ? "Mock" : "Live"),
  selected = ref(""),
  scenario = ref("normal"),
  detail = ref<Data>(),
  scope = ref("managed"),
  sha = ref(""),
  report = ref("junit"),
  environment = ref("QA"),
  source = ref(""),
  content = ref(""),
  executed = ref("");
const repos = computed<Data[]>(() => d.value.repositories || []);
const repo = computed(
  () =>
    repos.value.find((x) => x.id === selected.value) ||
    repos.value.find((x) =>
      d.value.links?.some(
        (a: Data) => a.id === route.query.link && a.repo_id === x.id,
      ),
    ) ||
    repos.value.find((x) =>
      d.value.links?.some(
        (a: Data) => a.repo_id === x.id && a.requirement_id === rid.value,
      ),
    ) ||
    repos.value[0],
);
const links = computed(() =>
  (d.value.links || [])
    .filter(
      (x: Data) =>
        x.repo_id === repo.value?.id &&
        (!rid.value || x.requirement_id === rid.value),
    )
    .map((x: Data) => ({
      ...x,
      request: numberId(x.number) + " · v" + x.version,
      short: x.sha.slice(0, 9),
      status: label(x.state, s.en),
    })),
);
async function connect() {
  const v = await run("/repos", {
    name: name.value,
    mode: mode.value,
    scope: scope.value,
    reference:
      mode.value === "Mock" && r.value ? numberId(r.value.number) : null,
  });
  if (v) selected.value = v.id;
}
async function setup() {
  const x = await run("/demo/" + rid.value + "/repository");
  if (x) selected.value = x.id;
}
async function sync() {
  await run("/repos/" + repo.value.id + "/sync", { scenario: scenario.value });
  scenario.value = "normal";
  detail.value = undefined;
}
async function importFile(event: Event) {
  const file = (event.target as HTMLInputElement).files?.[0];
  content.value = "";
  if (!file) return;
  if (file.size > 524288 || !file.name.match(/\.(xml|json)$/i)) {
    s.error = t(
      "僅接受 512 KiB 內的 XML 或 JSON",
      "Only XML or JSON up to 512 KiB",
    );
    return;
  }
  source.value = file.name;
  content.value = await file.text();
  report.value = file.name.endsWith(".json") ? "playwright" : "junit";
}
const runs = computed<Data[]>(() => d.value.runs || []);
const picked = computed(() => runs.value.find((x) => x.sha === sha.value));
async function upload() {
  if (!picked.value) return;
  await doImport();
}
const doImport = async () => {
  const item = runs.value.find((x) => x.sha === sha.value);
  if (item) await submitReport(item);
};
async function submitReport(item: Data) {
  const res = await runApi("/ci/reports", {
    ...target.value,
    repo_id: item.repo_id,
    sha: sha.value,
    content: content.value,
    format: report.value,
    source: source.value,
    executed: new Date(executed.value).toISOString(),
    environment: environment.value,
  });
  if (res) content.value = "";
}
const runApi = useRc().run;
const trend = computed(() => ({
  tooltip: { trigger: "axis" },
  grid: { left: 42, right: 20, bottom: 30, top: 16 },
  xAxis: {
    type: "category" as const,
    data: runs.value.map((x) => "#" + x.id).reverse(),
  },
  yAxis: { type: "value" as const },
  series: [
    {
      type: "line" as const,
      symbolSize: 9,
      label: { show: runs.value.length === 1, formatter: "{c}s" },
      areaStyle: { opacity: 0.09 },
      data: runs.value.map((x) => x.duration).reverse(),
      color: "#665ae9",
    },
  ],
}));
</script>
<template>
  <template v-if="page === 'github'">
    <p class="answer" v-if="!s.me?.demo && !s.me?.providers?.GITHUB">
      {{
        t(
          "尚未連接 GitHub。可先在任務頁追蹤團隊工作。",
          "GitHub is not connected. Track work on the tasks page.",
        )
      }}
      <RouterLink to="/tasks">{{ t("任務與進度", "Tasks") }} →</RouterLink>
    </p>
    <section
      class="panel col"
      v-else-if="s.canEdit && (s.me?.demo || s.me?.role === 'Admin')"
    >
      <header class="row between">
        <h2>{{ t("連結儲存庫", "Connect a repository") }}</h2>
        <button
          v-if="r?.demo && r.status === 'Jira Created'"
          class="primary"
          @click="setup"
        >
          {{ t("載入模擬 PR", "Load simulated PR") }}
        </button>
      </header>
      <form class="row" @submit.prevent="connect">
        <input
          required
          aria-label="Repository"
          class="stretch"
          v-model="name"
          placeholder="owner/repo"
        /><select
          v-if="s.me?.role === 'Admin'"
          v-model="mode"
          aria-label="Provider"
        >
          <option v-if="s.me?.demo" value="Mock">
            {{ t("工作區模擬", "Simulated") }}
          </option>
          <option value="Live">
            {{ t("外部服務", "External service") }}
          </option></select
        ><select v-model="scope" aria-label="Scope">
          <option value="managed">{{ t("受管理專案", "Managed") }}</option>
          <option value="internal">SpecFlow CI</option></select
        ><button class="primary">
          {{ t("連結並讀取", "Connect & read") }}
        </button>
      </form>
      <p class="sub">
        {{
          t(
            "僅唯讀。由工單或需求編號辨識的結果需要人工確認才計入追溯。",
            "Read only. Candidates require human confirmation before they count as evidence.",
          )
        }}
      </p>
    </section>
    <template v-if="repo">
      <section class="panel col">
        <div class="row">
          <select
            aria-label="Active repository"
            :value="repo.id"
            @change="
              selected = ($event.target as HTMLSelectElement).value;
              detail = undefined;
            "
          >
            <option v-for="x in repos" :key="x.id" :value="x.id">
              {{ s.displayName(x.name) }} · {{ s.modeLabel(x.mode) }}
            </option>
          </select>
          <span class="tag">{{ repo.scope }}</span><small class="stretch">{{
            stamp(repo.synced)
          }}</small>
          <template v-if="s.canEdit"
            ><select
              aria-label="Git scenario"
              v-if="repo.mode === 'Mock'"
              v-model="scenario"
            >
              <option value="normal">
                {{ t("讀取現況", "Current state") }}
              </option>
              <option value="failed_ci">
                {{ t("CI 失敗", "CI failure") }}
              </option>
              <option value="fixed">{{ t("工程修正", "Fixed commit") }}</option>
              <option value="failure">{{ t("同步失敗", "Sync error") }}</option>
              <option value="limited">429</option></select
            ><button :disabled="!repo.enabled" @click="sync">
              {{ t("同步儲存庫", "Sync repository") }}
            </button></template
          >
          <button
            v-if="s.me?.role === 'Admin'"
            @click="
              run(
                '/repos/' + repo.id + '?enabled=' + !repo.enabled,
                {},
                'PATCH',
              )
            "
          >
            {{ repo.enabled ? t("停用", "Disable") : t("啟用", "Enable") }}
          </button>
        </div>
        <p v-if="repo.failures" class="warn">
          {{ t("讀取失敗，下次重試", "Read failed. Next retry") }}
          {{ stamp(repo.due) }}
        </p>
        <p>
          {{ repo.data.description }} · {{ repo.data.default_branch }} ·
          {{ repo.data.private ? "Private" : "Public" }}
        </p>
        <details>
          <summary>
            {{ t("分支與貢獻者", "Branches and contributors") }}
          </summary>
          <p v-for="x in repo.data.branches" :key="x.name">
            {{ x.name }} · {{ x.sha }} {{ x.protected ? "· Protected" : "" }}
          </p>
          <p v-for="x in repo.data.contributors" :key="x.login">
            {{ x.login }} · {{ x.count }}
          </p>
        </details>
      </section>
      <h2>Pull requests</h2>
      <Grid
        :rows="repo.data.pulls || []"
        :cols="{
          number: '#',
          title: t('標題', 'Title'),
          review: t('審查', 'Review'),
          author: t('作者', 'Author'),
          state: t('狀態', 'State'),
          merged: t('合併', 'Merged'),
          file_count: t('檔案', 'Files'),
        }"
        ><template #default="{ row }"
          ><button @click="detail = row">{{ t("檢視", "Inspect") }}</button
          ><button
            v-if="s.canEdit && r && repo.scope === 'managed'"
            @click="
              run('/links', {
                ...target,
                repo_id: repo.id,
                pr: row.number,
                sha: row.sha,
              })
            "
          >
            {{ t("指定關聯", "Link") }}
          </button></template
        ></Grid
      >
      <div v-if="detail" class="panel col">
        <h2>{{ detail.title }}</h2>
        <p>{{ detail.description }}</p>
        <p class="path">{{ detail.branch }} · {{ detail.sha }}</p>
        <p>{{ asText(detail.files) }}</p>
        <a
          v-if="repo.mode === 'Live'"
          :href="'https://github.com/' + repo.name + '/pull/' + detail.number"
          target="_blank"
          rel="noopener"
          >GitHub ↗</a
        >
      </div>
      <h2>{{ t("需求關聯", "Requirement links") }}</h2>
      <Grid
        :rows="links"
        :cols="{
          request: t('需求', 'Request'),
          jira: 'Jira',
          pr: 'PR',
          short: 'SHA',
          reason: t('依據', 'Source'),
          status: t('關聯', 'Link'),
        }"
      >
        <template #default="{ row }"
          ><RouterLink :to="'/requirements/' + row.requirement_id">↗</RouterLink
          ><template v-if="s.canEdit"
            ><button
              v-if="row.state !== 'Confirmed'"
              class="primary"
              @click="run('/links/' + row.id + '?state=Confirmed', {}, 'PATCH')"
            >
              {{ t("確認關聯", "Confirm link") }}</button
            ><button
              v-if="row.state !== 'Rejected'"
              @click="run('/links/' + row.id + '?state=Rejected', {}, 'PATCH')"
            >
              {{
                row.state === "Confirmed"
                  ? t("解除", "Unlink")
                  : t("拒絕", "Reject")
              }}
            </button></template
          ></template
        ></Grid
      >
      <details class="panel">
        <summary>{{ t("提交紀錄", "Commit history") }}</summary>
        <Grid
          :rows="repo.data.commits || []"
          :cols="{
            sha: 'SHA',
            message: t('訊息', 'Message'),
            author: t('作者', 'Author'),
          }"
          ><template #default="{ row }"
            ><button
              v-if="s.canEdit && r && repo.scope === 'managed'"
              @click="
                run('/links', { ...target, repo_id: repo.id, sha: row.sha })
              "
            >
              {{ t("指定關聯", "Link") }}
            </button></template
          ></Grid
        >
      </details>
      <details class="panel">
        <summary>{{ t("同步歷史", "Sync history") }}</summary>
        <Grid
          :rows="d.history.filter((x: Data) => x.repo_id === repo.id)"
          :cols="{
            created_at: t('時間', 'Time'),
            trigger: t('來源', 'Trigger'),
            outcome: t('結果', 'Result'),
            code: t('代碼', 'Code'),
            retry: t('重試', 'Retry'),
          }"
        />
      </details>
    </template>
    <p v-else class="empty">
      {{ t("尚未連結儲存庫", "No repository linked") }}
    </p>
  </template>
  <template v-else>
    <div class="row">
      <button
        v-for="x in ['managed', 'internal']"
        :class="{ chosen: (query.scope || 'managed') === x }"
        :key="x"
        @click="
          query.scope = x;
          detail = undefined;
          fetchData();
        "
      >
        {{
          x === "managed" ? t("受管理專案", "Managed projects") : "SpecFlow CI"
        }}
      </button>
    </div>
    <div class="metrics">
      <div
        v-for="[k, cn, en] in [
          ['build', '建置成功率', 'Build success'],
          ['tests', '測試工作成功率', 'Test jobs'],
          ['imported', '報告通過率', 'Imported pass rate'],
        ]"
        :key="k"
      >
        {{ t(cn, en) }}<b>{{ pct(d[k]?.value) }}</b
        ><small>{{ d[k]?.numerator }} / {{ d[k]?.denominator }}</small>
      </div>
    </div>
    <section class="panel" v-if="runs.length">
      <h2>{{ t("執行時間趨勢（秒）", "Duration in seconds") }}</h2>
      <Chart class="spark" :option="trend" />
    </section>
    <Grid
      :rows="runs"
      :cols="{
        repo: t('儲存庫', 'Repository'),
        mode: t('模式', 'Mode'),
        name: t('流程', 'Workflow'),
        pr: 'PR',
        result: t('結果', 'Result'),
        duration: 's',
        failure: t('分類', 'Failure'),
        attempt: t('次數', 'Attempt'),
        sha: 'SHA',
      }"
      ><template #default="{ row }"
        ><button
          @click="
            detail = row;
            sha = row.sha;
          "
        >
          {{ t("工作與成品", "Jobs & artifacts") }}
        </button></template
      ></Grid
    >
    <section class="panel" v-if="detail">
      <b>{{ detail.status }} · {{ detail.started }}</b>
      <p>{{ asText(detail.jobs) }}</p>
      <p>{{ asText(detail.artifacts) }}</p>
    </section>
    <form
      v-if="s.me?.role !== 'Viewer' && query.scope !== 'internal'"
      class="panel col"
      @submit.prevent="upload"
    >
      <h2>{{ t("匯入測試報告", "Import test report") }}</h2>
      <p class="sub">
        {{
          t(
            "請選擇需求及已確認關聯的提交。接受 JUnit、pytest XML 與 Playwright JSON，最大 512 KiB。",
            "Select a request and confirmed SHA. JUnit, pytest XML or Playwright JSON up to 512 KiB.",
          )
        }}
      </p>
      <div class="formGrid">
        <label
          >Commit SHA<select required v-model="sha">
            <option v-for="x in runs" :key="x.id" :value="x.sha">
              {{ s.displayName(x.repo) }} · {{ x.sha }}
            </option>
          </select></label
        ><label
          >{{ t("執行時間", "Execution time")
          }}<input type="datetime-local" required v-model="executed" /></label
        ><label
          >{{ t("環境", "Environment")
          }}<input required v-model="environment" /></label
        ><label
          >{{ t("報告", "Report")
          }}<input type="file" accept=".xml,.json" @change="importFile"
        /></label>
      </div>
      <div class="row">
        <select v-model="report" aria-label="Format">
          <option>junit</option>
          <option>pytest</option>
          <option>playwright</option></select
        ><button class="primary" :disabled="!r || !content">
          {{ t("匯入", "Import") }}
        </button>
      </div>
    </form>
    <Grid
      v-if="d.reports?.length"
      :rows="d.reports"
      :cols="{
        source: t('來源', 'Source'),
        environment: t('環境', 'Environment'),
        executed: t('時間', 'Time'),
        sha: 'SHA',
        data: t('結果', 'Results'),
      }"
    />
  </template>
</template>
