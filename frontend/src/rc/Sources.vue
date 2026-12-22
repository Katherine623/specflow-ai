<script setup lang="ts">
import { computed, ref, reactive, onMounted } from "vue";
import { useRoute } from "vue-router";
import { useStore, type Data } from "../store";
import { useRc, asText } from "./shared";
import Grid from "./Grid.vue";
import MeetingTask from "./MeetingTask.vue";
const { data: d, page, run, query, fetchData } = useRc(),
  s = useStore(),
  { t } = s;
const services: Record<string, string> = {
  GITHUB: "GitHub",
  SALESFORCE: "Salesforce",
  CONFLUENCE: "Confluence",
  GRAPH: "Microsoft Teams",
};
const admin = computed(() => s.me?.role === "Admin");
const mode = ref(s.me?.demo ? "Mock" : "Live"),
  full = ref(false),
  detail = ref<Data>(),
  consent = ref(false),
  pageId = ref(s.me?.demo ? "13" : ""),
  revised = ref(false);
const actionStatus = computed<Record<string, string>>(() => ({
  Open: t("待處理", "Open"),
  "In Progress": t("進行中", "In Progress"),
  Blocked: t("受阻", "Blocked"),
  Done: t("已完成", "Done"),
}));
const meeting = reactive({
    mode: s.me?.demo ? "Mock" : "Manual",
    title: s.me?.demo ? "代理權限確認會議" : "",
    notes: "",
    meeting: "",
    transcript: "",
    consent: false,
  }),
  q = ref(""),
  body = ref(""),
  title = ref(""),
  kind = ref("Specification"),
  access = ref("private"),
  prev = ref<string>(),
  preview = ref(""),
  filter = ref("");
const route = useRoute();
const meetingProject = computed(() =>
  page === "meetings" && typeof route.query.project === "string"
    ? route.query.project
    : "",
);
if (meetingProject.value) {
  meeting.mode = "Manual";
  meeting.title = "";
}
const kinds = [
  "Specification",
  "OpenAPI",
  "Architecture",
  "Jira",
  "History",
  "Notes",
  "Code",
  "Diff",
  "SQL",
  "Confluence draft",
];
async function show(id?: string) {
  query.value.doc = id;
  await fetchData();
}
onMounted(() => {
  if (page === "knowledge" && route.query.doc) show(String(route.query.doc));
});
async function search() {
  query.value = { q: q.value, kind: filter.value };
  await fetchData();
}
async function wiki() {
  const x = await run("/knowledge/confluence", {
    page: pageId.value,
    mode: mode.value,
    revised: revised.value,
  });
  if (x) await show(x.id);
}
async function save() {
  const x = await run("/knowledge", {
    title: title.value,
    body: body.value,
    kind: kind.value,
    access: access.value,
    previous: prev.value,
  });
  if (x) {
    title.value = body.value = "";
    prev.value = undefined;
    query.value = {};
    await show(x.id);
  }
}
function edit() {
  const x = d.value.selected;
  title.value = x.title;
  body.value = x.body;
  kind.value = x.kind;
  access.value = x.access;
  prev.value = x.id;
}
async function revoke(id: string) {
  query.value = {};
  await run("/knowledge/" + id + "/revoke");
}
function draft() {
  kind.value = "Confluence draft";
  title.value = q.value || "Draft";
  access.value = "private";
  prev.value = undefined;
  body.value = (d.value.matches || [])
    .map(
      (x: Data) =>
        x.title + " v" + x.revision + "\n" + x.quote + "\n" + x.source,
    )
    .join("\n\n");
}
const meetingKeys = [
  ["decisions", "決議", "Decisions"],
  ["requirements", "需求", "Requirements"],
  ["questions", "問題", "Open questions"],
  ["risks", "風險", "Risks"],
  ["dependencies", "相依", "Dependencies"],
  ["followups", "後續", "Follow-ups"],
];
</script>
<template>
  <template v-if="page === 'integrations'">
    <p class="answer">
      {{
        t(
          "只有獲授權的管理員能設定外部服務。",
          "Credentials are server-side. Live setup is restricted to authorized administrators.",
        )
      }}
    </p>
    <div class="cards">
      <article
        class="panel"
        v-for="[name, slug, settings] in [
          [
            'GITHUB',
            'github',
            'GITHUB_INSTALLATION_TOKEN · GITHUB_REPOSITORIES',
          ],
          ['SALESFORCE', 'crm', 'SALESFORCE_URL · SALESFORCE_ACCESS_TOKEN'],
          ['CONFLUENCE', 'knowledge', 'CONFLUENCE_CLOUD_ID · CONFLUENCE_TOKEN'],
          ['GRAPH', 'meetings', 'GRAPH_TOKEN · GRAPH_MEMBER_ID'],
        ]"
        :key="name"
      >
        <div class="row between w-full">
          <h2>{{ services[name] || name }}</h2>
          <span class="tag">{{ s.connection(d.providers[name]?.mode) }}</span>
        </div>
        <p>
          {{
            d.providers[name]?.configured
              ? t("憑證已設定，仍需驗證", "Configured, validation pending")
              : t("未設定外部憑證", "No live credentials")
          }}
        </p>
        <details v-if="admin">
          <summary>{{ t("技術設定", "Technical setup") }}</summary>
          <p class="path">{{ settings }}</p>
          <p v-if="name === 'GITHUB'">
            Webhook ·
            {{ d.github_webhook ? t("已啟用", "On") : t("未啟用", "Off") }} ·
            {{ d.github_interval }} {{ t("秒", "s") }}
          </p>
        </details>
        <RouterLink :to="'/' + slug"
          >{{ t("來源與同步設定", "Source & sync settings") }} →</RouterLink
        >
      </article>
      <section class="panel">
        <h2>
          Jira ·
          {{ s.connection(s.me?.jira) }}
        </h2>
        <p>
          AI ·
          {{ s.analysisSource(s.me?.ai) }}
        </p>
        <RouterLink to="/settings"
          >{{ t("設定及連線檢查", "Settings & connection test") }} →</RouterLink
        >
      </section>
    </div>
  </template>
  <template v-else-if="page === 'crm'">
    <p v-if="!s.me?.demo && !s.me?.providers?.SALESFORCE" class="answer">
      {{
        t(
          "尚未連接 Salesforce。你可以先從「新增需求」記錄客戶案件。",
          "Salesforce is not connected. Start with a new request.",
        )
      }}
      <RouterLink to="/new" v-if="s.canEdit"
        >{{ t("新增需求", "New request") }} →</RouterLink
      >
    </p>
    <div class="panel row" v-else-if="s.canEdit && (s.me?.demo || admin)">
      <b>Salesforce {{ admin ? "" : " · " + s.modeLabel(mode) }}</b
      ><select v-if="admin" v-model="mode" aria-label="CRM mode">
        <option v-if="s.me?.demo" value="Mock">
          {{ t("工作區模擬", "Simulated") }}
        </option>
        <option value="Live">
          {{ t("外部服務", "External service") }}
        </option></select
      ><label class="tick"
        ><input type="checkbox" v-model="full" />{{
          t("完整重新讀取", "Full refresh")
        }}</label
      ><button
        class="primary"
        @click="
          detail = undefined;
          run('/crm/sync?mode=' + mode + '&full=' + full);
        "
      >
        {{ t("同步客戶案件", "Sync cases") }}
      </button>
    </div>
    <Grid
      :rows="d.items.map((x: Data) => ({ ...x, ...x.data }))"
      :cols="{
        mode: t('模式', 'Mode'),
        number: 'Case',
        account: t('客戶', 'Account'),
        title: t('案件', 'Subject'),
        priority: t('優先', 'Priority'),
        status: t('狀態', 'Status'),
        modified: t('更新', 'Modified'),
      }"
      ><template #default="{ row }"
        ><button @click="detail = row">{{ t("歷程", "History") }}</button
        ><RouterLink
          v-if="row.requirement_id"
          :to="'/requirements/' + row.requirement_id"
          >{{ t("查看需求", "Request") }}</RouterLink
        ><button
          v-else-if="s.canEdit"
          @click="
            run(
              '/crm/' +
                d.items.find(
                  (x: Data) =>
                    x.external === row.external && x.mode === row.mode,
                ).id +
                '/draft?confirm=true',
            )
          "
        >
          {{ t("確認轉為需求", "Import request") }}
        </button></template
      ></Grid
    >
    <div v-if="detail" class="panel col">
      <h2>{{ detail.title }}</h2>
      <p>{{ detail.description }}</p>
      <p>{{ detail.contact }} · {{ asText(detail.opportunities) }}</p>
      <p>{{ detail.created }} → {{ detail.modified }}</p>
      <p class="soft" v-for="x in detail.history" :key="x.modified">
        {{ x.modified }} · {{ x.status }} · {{ x.priority }} ·
        {{ x.description }}
      </p>
    </div>
  </template>
  <template v-else-if="page === 'meetings'">
    <div v-if="meetingProject" class="panel row between wrap">
      <RouterLink
        class="link"
        :to="{
          path: '/projects',
          query: { project: meetingProject, view: 'governance' },
        }"
        >← {{ meetingProject }}</RouterLink
      >
      <RouterLink class="link" to="/meetings">{{
        t("我的全部會議", "All my meetings")
      }}</RouterLink>
    </div>
    <form
      v-if="s.canEdit"
      class="panel col"
      @submit.prevent="
        run(
          '/meetings',
          meetingProject ? { ...meeting, project: meetingProject } : meeting,
        )
      "
    >
      <div class="row">
        <select aria-label="Meeting mode" v-model="meeting.mode">
          <option v-if="s.me?.demo" value="Mock">
            {{ t("工作區模擬", "Simulated") }}
          </option>
          <option value="Manual">{{ t("手動輸入", "Manual") }}</option>
          <option
            v-if="admin && (s.me?.demo || s.me?.providers?.GRAPH)"
            value="Live"
          >
            {{ t("從 Teams 匯入", "Import from Teams") }}
          </option></select
        ><input
          class="stretch"
          v-model="meeting.title"
          required
          :placeholder="t('會議標題', 'Title')"
          aria-label="Meeting title"
        /><button class="primary">
          {{ t("整理會議", "Analyze meeting") }}
        </button>
      </div>
      <textarea
        v-if="meeting.mode === 'Manual'"
        required
        v-model="meeting.notes"
        :placeholder="
          t(
            '貼上獲授權的會議紀錄，使用「決議」「待辦」「負責人」「期限」等標記。',
            'Paste authorized notes with Decision, Action, Owner and Due labels.',
          )
        "
      />
      <template v-if="meeting.mode === 'Live'"
        ><input
          placeholder="Meeting ID"
          required
          v-model="meeting.meeting"
        /><input
          placeholder="Transcript ID"
          required
          v-model="meeting.transcript"
        /><label class="tick"
          ><input type="checkbox" required v-model="meeting.consent" />{{
            t(
              "我已取得此會議逐字稿的讀取授權",
              "I have permission to import this transcript",
            )
          }}</label
        ></template
      >
      <small>{{
        t(
          "只供本人檢視，不自動寄信或傳送外部訊息。",
          "Private to you. No automated emails or external messages.",
        )
      }}</small>
    </form>
    <p class="empty" v-if="!d.items.length">
      {{
        meetingProject
          ? t(
              "此專案尚無你的會議紀錄。",
              "No personal notes for this project yet.",
            )
          : t("尚無會議", "No meetings")
      }}
    </p>
    <article class="panel col" v-for="x in d.items" :key="x.id">
      <div class="row between">
        <h2>{{ x.title }}</h2>
        <span class="tag">{{ s.modeLabel(x.mode) }}</span>
      </div>
      <p class="answer">{{ s.en ? x.summary.en : x.summary.zh }}</p>
      <div class="pair">
        <div class="soft" v-for="[k, zh, en] in meetingKeys" :key="k">
          <b>{{ t(zh, en) }}</b>
          <p>{{ x.summary[k].join("\n") || "—" }}</p>
        </div>
      </div>
      <div
        class="listRow meetingRow"
        v-for="(task, n) in x.summary.actions"
        :key="n"
      >
        <div class="stretch">
          <b>{{ task.task }}</b><small v-if="task.evidence !== task.task">{{
            task.evidence
          }}</small>
        </div>
        <RouterLink
          v-if="task.linked"
          class="link"
          :to="{ path: '/tasks', query: { task: task.linked.id } }"
        >
          {{ task.linked.title }} · {{ task.linked.owner }} ·
          {{ task.linked.due || t("未排期", "Unscheduled") }} ·
          {{ actionStatus[task.status] }} →
        </RouterLink>
        <template v-else>
          <span
            >{{ task.owner || t("負責人待確認", "Owner unknown") }} ·
            {{ task.due || t("期限待確認", "Date unknown") }}</span
          ><select
            aria-label="Action status"
            :disabled="!s.canEdit"
            :value="task.status"
            @change="
              run(
                '/meetings/' +
                  x.id +
                  '/actions/' +
                  n +
                  '?status=' +
                  encodeURIComponent(
                    ($event.target as HTMLSelectElement).value,
                  ),
                {},
                'PATCH',
              )
            "
          >
            <option
              v-for="key in ['Open', 'In Progress', 'Done']"
              :key="key"
              :value="key"
            >
              {{ actionStatus[key] }}
            </option>
          </select>
          <MeetingTask
            v-if="s.canEdit"
            :meeting="x"
            :action="task"
            :index="Number(n)"
          />
        </template>
      </div>
      <details>
        <summary>
          {{ t("比對歷史需求與原文", "Related requests and notes") }}
        </summary>
        <p>{{ x.body }}</p>
        <div class="row">
          <RouterLink
            v-for="y in x.related"
            :key="y.rid"
            :to="'/requirements/' + y.rid"
            >{{ y.title }}</RouterLink
          >
        </div>
      </details>
      <details>
        <summary>{{ t("信件及 Jira 草稿", "Email and Jira drafts") }}</summary>
        <p>{{ s.en ? x.summary.mail_en : x.summary.mail }}</p>
        <p class="soft">Jira · {{ x.summary.jira }}</p>
      </details>
      <RouterLink
        v-if="x.requirement_id"
        :to="'/requirements/' + x.requirement_id"
        >{{ t("檢視需求", "View request") }}</RouterLink
      >
      <template v-else-if="s.canEdit"
        ><label class="tick"
          ><input
            type="checkbox"
            :checked="preview === x.id && consent"
            @change="
              preview = x.id;
              consent = ($event.target as HTMLInputElement).checked;
            "
          />{{
            t(
              "同意將需求及決議分享給組織成員",
              "Share requests and decisions with members",
            )
          }}</label
        >
        <div class="soft" v-if="consent && preview === x.id">
          <strong>{{
            t("將分享的標題與內容", "Title and text to share")
          }}</strong>
          <p>{{ x.title }}</p>
          <p style="white-space: pre-wrap">
            {{ x.summary.jira.slice(0, 30000) }}
          </p>
        </div>
        <button
          :disabled="!consent || preview !== x.id"
          @click="run('/meetings/' + x.id + '/draft?confirm=true')"
        >
          {{ t("建立需求草稿", "Create request draft") }}
        </button></template
      >
    </article></template
  >
  <template v-else>
    <form class="panel row" @submit.prevent="search">
      <input
        type="search"
        aria-label="Knowledge search"
        class="stretch"
        v-model="q"
        :placeholder="
          t('搜尋或詢問企業知識', 'Search or ask your knowledge base')
        "
      /><select v-model="filter" aria-label="Document type">
        <option value="">{{ t("全部來源", "All types") }}</option>
        <option v-for="x in [...kinds, 'Confluence', 'Meeting']" :key="x">
          {{ x }}
        </option></select
      ><button class="primary">{{ t("檢索與問答", "Search & answer") }}</button>
    </form>
    <section v-if="query.q" class="panel col">
      <p class="answer">
        {{ d.answer || t("找不到可引用資料", "No accessible citations") }}
      </p>
      <div class="listRow" v-for="x in d.matches" :key="x.id + x.chunk">
        <button @click="show(x.id)">
          {{ x.title }} · v{{ x.revision }} #{{ x.chunk }}</button
        ><span
          >{{ t("關鍵字", "Keyword") }} {{ x.keyword }} ·
          {{ t("概念相似", "Semantic") }} {{ x.semantic }}</span
        ><span v-if="x.conflict" class="tag bad">{{
          t("可能衝突", "Possible conflict")
        }}</span>
        <p>{{ x.quote }}</p>
      </div>
      <p>
        {{ t("歷史解法", "Prior solutions") }} ·
        {{ d.solutions?.map((x: Data) => x.title).join(" · ") || "—" }}
      </p>
      <div class="row">
        <RouterLink v-for="x in d.related" :key="x.number" :to="x.source">{{
          x.title
        }}</RouterLink>
      </div>
      <button v-if="d.matches?.length && s.canEdit" @click="draft">
        {{ t("產生私人 Confluence 草稿", "Draft a private Confluence page") }}
      </button>
    </section>
    <form
      v-if="s.canEdit && (s.me?.demo || (admin && s.me?.providers?.CONFLUENCE))"
      @submit.prevent="wiki"
      class="panel row"
    >
      <b>Confluence</b
      ><select aria-label="Wiki mode" v-model="mode" v-if="admin">
        <option v-if="s.me?.demo" value="Mock">
          {{ t("工作區模擬", "Simulated") }}
        </option>
        <option value="Live">
          {{ t("外部服務", "External service") }}
        </option></select
      ><input
        v-model="pageId"
        required
        aria-label="Page ID"
        placeholder="Page ID"
      /><label v-if="mode === 'Mock'" class="tick"
        ><input type="checkbox" v-model="revised" />{{
          t("模擬新版", "Updated revision")
        }}</label
      ><button>{{ t("匯入頁面", "Import page") }}</button>
    </form>
    <Grid
      :rows="d.items"
      :cols="{
        title: t('文件', 'Document'),
        kind: t('類別', 'Type'),
        revision: t('版本', 'Version'),
        access: t('權限', 'Access'),
        mode: t('來源', 'Source'),
      }"
      ><template #default="{ row }"
        ><button @click="show(row.id)">{{ t("開啟", "Open") }}</button
        ><button
          v-if="s.canEdit && (row.mine || admin)"
          @click="revoke(row.id)"
        >
          {{ t("撤銷檢索", "Revoke") }}
        </button></template
      ></Grid
    >
    <section v-if="d.selected" class="panel col">
      <h2>{{ d.selected.title }}</h2>
      <pre>{{ d.selected.body }}</pre>
      <p>
        {{ d.selected.source }} ·
        {{ d.versions?.map((v: Data) => "v" + v.revision).join(" · ") }}
      </p>
      <button
        v-if="
          s.canEdit &&
          d.selected.mode === 'Manual' &&
          d.items.find((x: Data) => x.id === d.selected.id)?.mine
        "
        @click="edit"
      >
        {{ t("編輯新版", "Edit revision") }}
      </button>
    </section>
    <form class="panel col" @submit.prevent="save" v-if="s.canEdit">
      <h2>{{ t("新增或更新文件", "Add or revise a document") }}</h2>
      <div class="row">
        <input
          v-model="title"
          required
          class="stretch"
          aria-label="Document title"
          :placeholder="t('標題', 'Title')"
        /><select v-model="kind" aria-label="Type">
          <option v-for="x in kinds" :key="x">{{ x }}</option></select
        ><select aria-label="Access" v-model="access">
          <option value="private">{{ t("僅本人", "Private") }}</option>
          <option value="team">
            {{ t("組織共享", "Share with organization") }}
          </option>
        </select>
      </div>
      <textarea
        required
        v-model="body"
        aria-label="Document body"
        :placeholder="
          t(
            '貼入授權文件或 OpenAPI JSON，不要貼入金鑰',
            'Paste authorized text or OpenAPI JSON without credentials',
          )
        "
      /><button class="primary">{{ t("儲存並索引", "Save & index") }}</button>
    </form>
  </template>
</template>

<style scoped>
.meetingRow {
  flex-wrap: wrap;
  gap: 10px;
  overflow-wrap: anywhere;
}
.meetingRow .stretch {
  flex: 1 1 220px;
  min-width: 0;
}
.meetingRow a {
  max-width: 100%;
  white-space: normal;
}
</style>
