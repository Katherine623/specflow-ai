<script setup lang="ts">
import { computed, nextTick, onMounted, ref } from "vue";
import { useRouter } from "vue-router";
import {
  ArrowRight,
  CircleCheck,
  CircleDashed,
  ExternalLink,
  LoaderCircle,
  RefreshCw,
  RotateCcw,
} from "lucide-vue-next";
import Modal from "../Modal.vue";
import { ApiError, useStore, zh } from "../store";
import { stamp } from "../delivery";
import { appPath, externalUrl } from "../links";
import {
  actionPath,
  ordered,
  pick,
  systemName,
  type Hub,
  type HubEvent,
  type HubSystem,
} from "./hub";

const s = useStore(),
  { t } = s,
  router = useRouter();
const hub = ref<Hub>(),
  loading = ref(false),
  failed = ref(false),
  syncing = ref(""),
  acting = ref(""),
  filter = ref(""),
  notes = ref<Record<string, string>>({}),
  confirming = ref(false),
  resetting = ref(false),
  resetError = ref(""),
  resetButton = ref<HTMLButtonElement>();
let request = 0;
async function load() {
  const id = ++request;
  loading.value = true;
  failed.value = false;
  try {
    const value = await s.api("/hub");
    if (id === request) hub.value = value;
  } catch {
    if (id === request) failed.value = !hub.value;
  } finally {
    if (id === request) loading.value = false;
  }
}
onMounted(load);
const systems = computed(() => ordered(hub.value?.systems || []));
const admin = computed(() => s.me?.role === "Admin");
// 沒有任何已連線的系統時，重設沒有可清除的內容，因此不顯示。
const connected = computed(() =>
  systems.value.some((x) => x.status === "active"),
);
const events = computed(() =>
  (hub.value?.events || []).filter(
    (x) => !filter.value || x.system === filter.value,
  ),
);
const name = (system: string | HubSystem) =>
  systemName(system, hub.value?.systems);
const text = (item: object | null | undefined, field: string) =>
  s.displayName(pick(item, field, s.en));
const livePaths: Record<string, string> = {
  salesforce: "/crm",
  confluence: "/knowledge",
  jira: "/jira",
  github: "/github",
};
function statusLabel(status: string) {
  if (status === "configured") return t("已設定", "Configured");
  return status === "active"
    ? t("已連線", "Connected")
    : t("尚未設定", "Not configured");
}
// 409 代表目前沒有可同步的內容或尚未設定；在卡片上說明，不跳出錯誤提示。
function syncNote(e: ApiError) {
  if (e.status === 403)
    return t(
      "只有專案經理或管理員可以同步。",
      "Only project managers and admins can sync.",
    );
  const known =
    typeof e.detail === "string" && (s.en || zh[e.detail]) ? e.message : "";
  return known || t("目前沒有新的更新", "Nothing new to sync.");
}
async function sync(system: HubSystem) {
  if (syncing.value || resetting.value || !s.canEdit) return;
  syncing.value = system.key;
  notes.value = { ...notes.value, [system.key]: "" };
  try {
    const result = await s.api(
      "/hub/" + encodeURIComponent(system.key) + "/sync",
      "POST",
    );
    await load();
    const event: HubEvent | undefined = result?.event;
    if (
      hub.value &&
      event?.id &&
      !hub.value.events.some((x) => x.id === event.id)
    )
      hub.value.events.unshift(event);
    s.success(t("已同步 ", "Synced ") + name(system));
  } catch (e) {
    if (e instanceof ApiError && [403, 409].includes(e.status)) {
      s.error = "";
      notes.value = { ...notes.value, [system.key]: syncNote(e) };
    }
  } finally {
    syncing.value = "";
  }
}
async function run(event: HubEvent) {
  const action = event.action;
  const path = action?.kind === "post" ? actionPath(action.path) : "";
  if (!path || acting.value || resetting.value) return;
  acting.value = event.id;
  try {
    const result = await s.api(path, "POST");
    if (typeof result?.id === "string" && result.id)
      await router.push("/requirements/" + encodeURIComponent(result.id));
    else {
      s.success(t("已完成", "Done"));
      await load();
    }
  } catch {
    // 錯誤訊息由共用提示列顯示。
  } finally {
    acting.value = "";
  }
}
function askReset() {
  resetError.value = "";
  confirming.value = true;
}
function closeReset() {
  confirming.value = false;
  nextTick(() => resetButton.value?.focus());
}
async function reset() {
  if (resetting.value || !admin.value) return;
  resetting.value = true;
  resetError.value = "";
  try {
    await s.api("/hub/reset", "POST");
    filter.value = "";
    notes.value = {};
    await load();
    s.success(t("已重設整合資料", "Integration data reset"));
  } catch (e) {
    // 錯誤顯示在頁面上，不使用共用提示列。
    s.error = "";
    resetError.value =
      e instanceof ApiError && e.status === 403
        ? t(
            "只有管理員可以重設整合資料。",
            "Only admins can reset integration data.",
          )
        : e instanceof Error && e.message
          ? e.message
          : t(
              "無法重設整合資料，請稍後再試。",
              "Couldn't reset integration data. Try again later.",
            );
  } finally {
    resetting.value = false;
    closeReset();
  }
}
</script>
<template>
  <div class="hub">
    <header class="pageHead row between wrap">
      <div>
        <h1>{{ t("整合中心", "Integrations") }}</h1>
        <p>
          {{
            t(
              "查看 Salesforce、Confluence、Jira 與 GitHub 的連線狀態與最新動態。",
              "Connection status and the latest updates from Salesforce, Confluence, Jira and GitHub.",
            )
          }}
        </p>
      </div>
      <div class="hubTools">
        <button
          v-if="admin && connected"
          ref="resetButton"
          class="hubReset"
          :disabled="resetting || !!syncing || !!acting"
          @click="askReset"
        >
          <RotateCcw />{{ t("重設整合資料", "Reset integration data") }}
        </button>
        <button
          :aria-label="t('重新整理', 'Refresh')"
          :title="t('重新整理', 'Refresh')"
          :disabled="loading"
          @click="load"
        >
          <RefreshCw :class="{ spin: loading }" />
        </button>
      </div>
    </header>
    <p v-if="resetError" class="warn hubResetError" role="alert">
      {{ resetError }}
    </p>
    <p v-if="failed" class="warn" role="alert">
      {{ t("無法載入整合狀態。", "Couldn't load integrations.") }}
      <button @click="load">{{ t("重新載入", "Retry") }}</button>
    </p>
    <div v-else-if="!hub" class="empty" role="status">
      <LoaderCircle class="spin" />{{ t("載入中…", "Loading…") }}
    </div>
    <template v-else>
      <section class="hubCards" :aria-label="t('外部系統', 'External systems')">
        <article
          v-for="x in systems"
          :key="x.key"
          class="panel hubCard"
          :class="x.status"
          :aria-labelledby="'hub-' + x.key"
        >
          <header>
            <h2 :id="'hub-' + x.key">{{ name(x) }}</h2>
            <span class="hubStatus" :class="x.status"
              ><CircleCheck v-if="x.status === 'active'" /><CircleDashed
                v-else
              />{{ statusLabel(x.status) }}</span
            >
          </header>
          <p class="hubSummary">{{ text(x, "summary") || "—" }}</p>
          <dl>
            <dt>{{ t("最後同步", "Last sync") }}</dt>
            <dd>
              {{ x.last_sync ? stamp(x.last_sync) : t("尚未同步", "Never") }}
            </dd>
          </dl>
          <p v-if="notes[x.key]" class="hubNote" role="status">
            {{ notes[x.key] }}
          </p>
          <p v-else-if="x.status === 'not_configured'" class="hubNote">
            {{
              t(
                "管理員在伺服器完成連線設定後即可同步。",
                "An administrator can connect this system on the server.",
              )
            }}
          </p>
          <RouterLink
            v-if="x.status === 'configured' && livePaths[x.key]"
            class="hubSync"
            :to="livePaths[x.key]"
            >{{ t("查看", "Open") }} {{ name(x) }} <ArrowRight
          /></RouterLink>
          <button
            v-else-if="s.canEdit"
            class="hubSync"
            :disabled="x.status !== 'active' || !!syncing || resetting"
            :aria-label="t('立即同步 ', 'Sync now: ') + name(x)"
            @click="sync(x)"
          >
            <RefreshCw :class="{ spin: syncing === x.key }" />{{
              t("立即同步", "Sync now")
            }}
          </button>
        </article>
      </section>
      <section class="panel hubFeed" aria-labelledby="hub-feed">
        <header>
          <h2 id="hub-feed">{{ t("最新動態", "Latest updates") }}</h2>
          <div
            class="hubFilters"
            role="group"
            :aria-label="t('依系統篩選', 'Filter by system')"
          >
            <button :aria-pressed="!filter" @click="filter = ''">
              {{ t("全部", "All") }}
            </button>
            <button
              v-for="x in systems"
              :key="x.key"
              :aria-pressed="filter === x.key"
              @click="filter = x.key"
            >
              {{ name(x) }}
            </button>
          </div>
        </header>
        <p v-if="!events.length" class="hubEmpty">
          {{ t("目前沒有新的動態。", "No updates yet.") }}
        </p>
        <ol v-else class="hubEvents">
          <li v-for="e in events" :key="e.id">
            <span class="hubSystem">{{ name(e.system) }}</span>
            <div class="hubEvent">
              <strong>{{ text(e, "title") }}</strong>
              <p v-if="text(e, 'detail')">{{ text(e, "detail") }}</p>
              <small
                ><time :datetime="e.at">{{ stamp(e.at) }}</time></small
              >
            </div>
            <template v-if="e.action">
              <RouterLink
                v-if="e.action.kind === 'link' && appPath(e.action.href)"
                class="link hubAction"
                :to="appPath(e.action.href)"
                >{{ text(e.action, "label") }}<ArrowRight
              /></RouterLink>
              <a
                v-else-if="
                  e.action.kind === 'link' && externalUrl(e.action.href)
                "
                class="link hubAction"
                :href="externalUrl(e.action.href)"
                target="_blank"
                rel="noopener noreferrer"
                >{{ text(e.action, "label") }}<ExternalLink
              /></a>
              <button
                v-else-if="
                  e.action.kind === 'post' &&
                  s.canEdit &&
                  actionPath(e.action.path)
                "
                class="hubAction"
                :disabled="!!acting"
                @click="run(e)"
              >
                <LoaderCircle v-if="acting === e.id" class="spin" />{{
                  text(e.action, "label")
                }}
              </button>
            </template>
          </li>
        </ol>
      </section>
    </template>
    <Modal
      v-if="confirming"
      :title="t('重設整合資料', 'Reset integration data')"
      @close="resetting || closeReset()"
    >
      <p>
        {{
          t(
            "這會清除整合中心同步產生的客訴案件、規格頁、工單同步紀錄與儲存庫，四個系統再重新同步一次，故事從頭開始。已轉成需求的項目會保留。確定要重設嗎？",
            "This clears the cases, spec pages, issue sync history and repositories created by integration syncs, then syncs all four systems once so the story starts over. Requirements already created are kept. Reset now?",
          )
        }}
      </p>
      <div class="actions">
        <button :disabled="resetting" @click="closeReset">
          {{ t("取消", "Cancel") }}
        </button>
        <button class="hubDanger" :disabled="resetting" @click="reset">
          <LoaderCircle v-if="resetting" class="spin" />{{
            t("確認重設", "Reset")
          }}
        </button>
      </div>
    </Modal>
  </div>
</template>
<style scoped>
.hubTools {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}
.hub button.hubReset {
  color: var(--danger);
  border-color: color-mix(in srgb, var(--danger) 45%, transparent);
}
.hub button.hubReset:hover:not(:disabled) {
  color: var(--danger);
  background: color-mix(in srgb, var(--danger) 10%, transparent);
}
.hub button.hubReset:focus-visible,
.hub button.hubDanger:focus-visible {
  outline: 2px solid var(--danger);
  outline-offset: 2px;
}
.hub button.hubReset svg,
.hub button.hubDanger svg {
  width: 16px;
  height: 16px;
}
.hub button.hubDanger,
.hub button.hubDanger:hover:not(:disabled) {
  color: var(--paper);
  background: var(--danger);
  border-color: var(--danger);
}
.hub button.hubDanger:hover:not(:disabled) {
  background: color-mix(in srgb, var(--danger) 85%, #000);
}
.hubResetError {
  margin: 0 0 16px;
}
.hubCards {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(240px, 1fr));
  gap: 16px;
  margin-bottom: 22px;
}
.hubCard {
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding: 20px;
  background: var(--paper);
}
.hubCard header,
.hubFeed header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
}
.hubCard h2,
.hubFeed h2 {
  margin: 0;
}
.hubStatus {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  border-radius: 999px;
  padding: 3px 10px;
  font-size: 12.5px;
  font-weight: 600;
  background: var(--soft);
  color: var(--ink);
}
.hubStatus.active {
  color: var(--positive);
}
.hubStatus svg {
  width: 15px;
  height: 15px;
}
.hubSummary {
  margin: 0;
  color: var(--fig);
  line-height: 1.6;
  overflow-wrap: anywhere;
}
.hubCard dl {
  display: flex;
  gap: 8px;
  margin: 0;
  font-size: 13px;
  color: var(--muted);
}
.hubCard dd {
  margin: 0;
  color: var(--ink);
  text-align: left;
}
.hubNote {
  margin: 0;
  font-size: 13px;
  color: var(--muted);
}
.hubSync {
  margin-top: auto;
  align-self: flex-start;
}
.hubFeed {
  padding: 20px;
  background: var(--paper);
}
.hubFilters {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}
.hubFilters button[aria-pressed="true"] {
  background: var(--tint);
  color: var(--purple);
  border-color: var(--purple);
}
.hubEmpty {
  margin: 18px 0 4px;
  color: var(--muted);
}
.hubEvents {
  list-style: none;
  margin: 14px 0 0;
  padding: 0;
}
.hubEvents li {
  display: grid;
  grid-template-columns: 110px minmax(0, 1fr) auto;
  gap: 12px;
  align-items: start;
  padding: 14px 0;
  border-top: 1px solid var(--line);
}
.hubSystem {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--purple);
}
.hubEvent strong {
  display: block;
  color: var(--fig);
}
.hubEvent p {
  margin: 4px 0;
  color: var(--ink);
  font-size: 13.5px;
  line-height: 1.6;
  overflow-wrap: anywhere;
}
.hubEvent small {
  color: var(--muted);
}
.hubAction {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  white-space: nowrap;
}
.hubAction svg {
  width: 15px;
  height: 15px;
}
@media (max-width: 640px) {
  .hubEvents li {
    grid-template-columns: minmax(0, 1fr);
    gap: 6px;
  }
  .hubAction {
    justify-self: start;
  }
}
</style>
