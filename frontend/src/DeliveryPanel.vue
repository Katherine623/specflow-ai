<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { useStore } from "./store";
import { term, stamp, scenarios, type DeliveryDetails } from "./delivery";
import ProgressPill from "./ProgressPill.vue";
import {
  Layers,
  ExternalLink,
  RefreshCw,
  History,
  Clock3,
  ShieldCheck,
  FlaskConical,
  Inbox,
  LoaderCircle,
  ListChecks,
} from "lucide-vue-next";
const props = defineProps<{
  rid: string;
  issueId?: string;
  compact?: boolean;
}>();
const emit = defineEmits(["synced"]);
const s = useStore(),
  { t } = s,
  details = ref<DeliveryDetails>(),
  scenario = ref(""),
  working = ref(false),
  error = ref("");
const path = "/requirements/" + props.rid;
const d = computed(() => details.value?.current);
const tr = (x: string) => term(x, s.en);
const history = ref("runs");
const attrs = computed(() =>
  !d.value
    ? []
    : [
        [t("狀態類別", "Status category"), d.value.jira_category],
        [
          t("工程負責人", "Assignee"),
          d.value.assignee || t("未指派", "Unassigned"),
        ],
        [t("Jira 優先順序", "Jira priority"), d.value.jira_priority],
        [t("預定完成日", "Due date"), d.value.due_date],
        [t("解決結果", "Resolution"), d.value.resolution],
        [t("Jira 更新時間", "Jira updated"), stamp(d.value.jira_updated_at)],
        [
          t("最後同步成功", "Last successful sync"),
          stamp(d.value.last_synced_at),
        ],
        [
          t("下次排程", "Next scheduled sync"),
          details.value?.scheduled
            ? stamp(d.value.next_sync_at)
            : t("未啟用", "Disabled"),
        ],
      ],
);
async function load(id?: string) {
  working.value = true;
  scenario.value = "";
  error.value = "";
  try {
    details.value = await s.api(
      path + "/delivery" + (id ? "?issue_id=" + encodeURIComponent(id) : ""),
    );
  } catch {
    error.value = s.error;
  } finally {
    working.value = false;
  }
}
onMounted(() => load(props.issueId));
async function sync(reconcile = false) {
  if (working.value || !d.value) return;
  working.value = true;
  error.value = "";
  try {
    details.value = await s.api(path + "/sync", "POST", {
      issue_id: d.value.issue_id,
      scenario: reconcile ? null : scenario.value || null,
      reconcile,
    });
    scenario.value = "";
    if (d.value?.sync_state === "ok")
      s.success(t("已核對 Jira 進度", "Jira delivery checked"));
    emit("synced");
  } catch {
    error.value = s.error;
  } finally {
    working.value = false;
  }
}
function changes(keys: string[]) {
  return keys
    .filter(
      (x) => !["remote_updated_at", "category_key", "url", "key"].includes(x),
    )
    .map(tr)
    .join(" · ");
}
</script>
<template>
  <div class="deliveryPanel" :class="{ compact }">
    <div v-if="error" class="warn row between" role="alert">
      {{ error }}<button @click="load()">{{ t("重新載入", "Reload") }}</button>
    </div>
    <div v-if="!details && working" class="empty">
      <LoaderCircle class="spin" />{{ t("讀取進度中", "Loading delivery") }}
    </div>
    <template v-if="d && details">
      <section class="panel pad">
        <header class="row between wrap">
          <div class="row">
            <Layers class="accent" />
            <h2>{{ t("Jira 交付", "Jira delivery") }}</h2>
            <span class="modeLabel">{{ d.jira_mode }}</span>
          </div>
          <select
            v-if="details.items.length > 1"
            aria-label="Issue version"
            :disabled="working"
            :value="d.issue_id"
            @change="load(($event.target as HTMLSelectElement).value)"
          >
            <option
              v-for="x in details.items"
              :key="x.issue_id"
              :value="x.issue_id"
            >
              v{{ x.jira_version }} ·
              {{ s.issueLabel(x.jira_key, x.jira_mode) }}
            </option>
          </select>
          <button class="ghost" :disabled="working" @click="load(d.issue_id)">
            <RefreshCw :class="{ spin: working }" />{{
              t("重讀快照", "Reload snapshot")
            }}
          </button>
        </header>
        <p v-if="d.jira_version !== details.version" class="warn">
          {{
            t("此工單對應舊版需求", "This issue belongs to an earlier version")
          }}
          v{{ d.jira_version }} · {{ t("目前版本", "Current") }} v{{
            details.version
          }}
        </p>
        <div class="ticketHead">
          <a
            v-if="d.jira_mode === 'Live'"
            class="link row"
            :href="d.jira_url"
            target="_blank"
            rel="noopener noreferrer"
            >{{ s.issueLabel(d.jira_key, d.jira_mode) }} <ExternalLink
          /></a>
          <RouterLink v-else class="link row" :to="d.jira_url"
            >{{ s.issueLabel(d.jira_key, d.jira_mode) }} · v{{
              d.jira_version
            }}</RouterLink
          >
          <h2>
            {{ d.jira_summary || t("等候第一次同步", "Awaiting first sync") }}
          </h2>
          <div class="row wrap">
            <ProgressPill
              kind="stage"
              :value="d.stage"
              :text="d.jira_status"
            /><span class="muted">{{ t("風險", "Risk") }}</span
            ><ProgressPill kind="risk" :value="d.risk" /><strong
              v-if="d.overdue_days"
              class="red"
              >{{ t("逾期", "Overdue") }} {{ d.overdue_days }}
              {{ t("天", "days") }}</strong
            >
          </div>
        </div>
        <div class="ticketAttrs">
          <div v-for="([label, value], n) in attrs" :key="n">
            <small>{{ label }}</small><b>{{ value || "—" }}</b>
          </div>
        </div>
        <div class="uatNotice row">
          <ShieldCheck />{{
            t(
              "UAT 待獨立驗證，Jira 完成不代表驗收通過。",
              "UAT requires separate validation, even when Jira is done.",
            )
          }}
        </div>
      </section>
      <section class="panel pad">
        <header class="row between wrap">
          <h2 class="row"><Clock3 />{{ t("同步管理", "Synchronization") }}</h2>
          <ProgressPill kind="sync" :value="d.sync_state" />
        </header>
        <p v-if="!details.enabled" class="warn">
          {{
            t(
              "組織未啟用同步或未設定讀取權限。",
              "Sync is disabled or read access is not configured.",
            )
          }}
        </p>
        <p v-else class="muted">
          {{
            details.scheduled
              ? t(
                  "每 " + details.interval + " 秒自動讀取。",
                  "Reads every " + details.interval + " seconds.",
                )
              : t("背景同步未啟用。", "Background sync disabled.")
          }}
          {{
            t(
              "同步與進度對帳只會讀取工單。",
              "Sync and reconciliation are read-only.",
            )
          }}
        </p>
        <p v-if="d.sync_error" class="warn">
          {{ tr(d.sync_error) }} ·
          {{ t("保留最後有效資料", "Last valid snapshot retained")
          }}<br v-if="d.retry_after" />{{
            d.retry_after
              ? t("最早重試時間 ", "Retry after ") + stamp(d.retry_after)
              : ""
          }}
        </p>
        <template v-if="s.canEdit && details.enabled">
          <label v-if="d.jira_mode === 'Mock'" class="scenario"
            ><span class="row"
              ><FlaskConical />{{
                t("模擬同步情境", "Simulated sync scenario")
              }}</span
            >
            <select
              v-model="scenario"
              aria-label="Sync scenario"
              :disabled="working"
            >
              <option value="">
                {{ t("讀取目前工單", "Read current issue") }}
              </option>
              <option
                v-for="[key, cn, en] in scenarios"
                :key="key"
                :value="key"
              >
                {{ t(cn, en) }}
              </option>
            </select></label
          >
          <div class="row wrap">
            <button :disabled="working" class="primary" @click="sync()">
              <RefreshCw :class="{ spin: working }" />{{
                t("立即同步", "Sync now")
              }}</button
            ><button :disabled="working" @click="sync(true)">
              <ListChecks />{{ t("進度對帳", "Reconcile progress") }}
            </button>
          </div>
        </template>
      </section>
      <section class="panel pad records">
        <div class="row switcher">
          <History /><button
            v-for="[k, cn, en] in [
              ['runs', '同步紀錄', 'Sync log'],
              ['history', '狀態歷史', 'Status history'],
              ['webhooks', 'Webhook 事件', 'Webhooks'],
            ]"
            :key="k"
            :class="{ active: history === k }"
            @click="history = k"
          >
            {{ t(cn, en) }}
          </button>
        </div>
        <template v-if="history === 'runs'">
          <div v-for="(x, n) in details.runs" :key="n" class="record">
            <div class="row between wrap">
              <b>#{{ x.ordinal }} · {{ tr(x.trigger) }} · {{ tr(x.outcome) }}</b
              ><small>{{ stamp(x.created_at) }}</small>
            </div>
            <small v-if="x.name">{{ x.name }}</small><small
              >{{ x.code ? tr(x.code) : changes(x.changes)
              }}{{
                x.retry_at
                  ? " · " + t("重試", "Retry") + " " + stamp(x.retry_at)
                  : ""
              }}</small
            >
          </div></template
        >
        <template v-if="history === 'history'"
          ><div v-for="(x, n) in details.history" :key="n" class="record">
            <small
              >{{ x.key }} · v{{ x.number }} ·
              {{ stamp(x.remote_updated_at) }}</small
            ><b>{{ x.previous || "—" }} → {{ x.status }}</b>
          </div></template
        >
        <template v-if="history === 'webhooks'"
          ><div v-for="(x, n) in details.webhooks" :key="n" class="record">
            <b
              >{{ tr(x.state) }} · {{ t("去重", "Duplicates") }}
              {{ x.duplicates }}</b
            ><small>{{ stamp(x.event_at) }}</small>
          </div></template
        >
        <div
          v-if="!details[history as 'runs' | 'history' | 'webhooks'].length"
          class="empty"
        >
          <Inbox />{{ t("尚無紀錄", "No records yet") }}
        </div>
      </section>
    </template>
    <div v-else-if="!working && !error" class="panel empty">
      <Inbox />{{ t("尚無成功建立的 Jira 工單", "No linked Jira issue yet") }}
    </div>
  </div>
</template>
