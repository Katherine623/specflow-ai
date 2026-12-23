<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { useStore, numberId, date, initials, type Data } from "./store";
import { deliveryColumns, defaults, savedColumns, stamp } from "./delivery";
import { appPath, externalUrl } from "./links";
import {
  ArrowUp,
  ArrowDown,
  ArrowUpDown,
  PanelRightOpen,
  RefreshCw,
  ExternalLink,
  ChevronRight,
  Columns3,
} from "lucide-vue-next";
import DeliveryPanel from "./DeliveryPanel.vue";
import ProgressPill from "./ProgressPill.vue";
import Badge from "./Badge.vue";
import Modal from "./Modal.vue";

defineProps<{ items: Data[]; sort: string; desc: boolean }>();
const emit = defineEmits<{ order: [col: string]; refresh: [] }>();
const s = useStore(),
  { t } = s,
  key = "specflow.delivery.columns." + s.me!.id;
const visible = ref(savedColumns(localStorage.getItem(key)));
const fields = computed(() =>
  deliveryColumns.filter(([k]) => visible.value.includes(k)),
);
const customize = ref(false),
  drawer = ref<Data>(),
  working = ref(""),
  message = ref("");
watch(visible, (x) => localStorage.setItem(key, JSON.stringify(x)), {
  deep: true,
});
const dir = (row: Data) => "/requirements/" + row.id;
function show(row: Data) {
  drawer.value = row;
}
async function sync(row: Data) {
  if (working.value) return;
  working.value = row.id;
  message.value = "";
  try {
    const info = await s.api(dir(row) + "/sync", "POST", {
      issue_id: row.issue_id,
    });
    if (info.current.sync_state === "ok")
      s.success(
        t("同步成功", "Synced") +
          " · " +
          s.issueLabel(row.jira_key, row.jira_mode),
      );
    else
      message.value =
        s.issueLabel(row.jira_key, row.jira_mode) +
        " · " +
        t(
          "未能同步，請開啟詳情檢查重試時間。",
          "Sync failed. Open details to check the retry schedule.",
        );
    emit("refresh");
  } catch {
    message.value = s.error;
  } finally {
    working.value = "";
  }
}
defineExpose({ customize });
</script>
<template>
  <div v-if="message" class="warn">{{ message }}</div>
  <div class="overflow-x-auto deliveryGrid">
    <table>
      <thead>
        <tr>
          <th
            v-for="[k, cn, en] in fields"
            :key="k"
            :aria-sort="
              sort === k ? (desc ? 'descending' : 'ascending') : 'none'
            "
          >
            <button @click="emit('order', k)">
              {{ t(cn, en)
              }}<component
                :is="sort !== k ? ArrowUpDown : desc ? ArrowDown : ArrowUp"
              />
            </button>
          </th>
          <th>{{ t("操作", "Actions") }}</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="row in items" :key="row.id" @click="show(row)">
          <td
            v-for="[k, cn, en] in fields"
            :key="k"
            :data-col="k"
            :data-label="t(cn, en)"
          >
            <template v-if="k === 'title'">
              <RouterLink
                class="requestName"
                :to="dir(row)"
                @click.stop
                :title="s.displayName(row.title)"
                >{{ s.displayName(row.title) }}</RouterLink
              >
              <small
                >{{ numberId(row.number) }} · {{ s.displayName(row.customer) }}
                <template v-if="!visible.includes('status')">
                  · {{ s.tr(row.status) }}</template
                ></small
              >
            </template>
            <template v-else-if="k === 'jira_key' && row.issue_id">
              <a
                v-if="row.jira_mode === 'Live' && externalUrl(row.jira_url)"
                class="link row"
                :href="externalUrl(row.jira_url)"
                target="_blank"
                rel="noopener noreferrer"
                @click.stop
                >{{ s.issueLabel(row.jira_key, row.jira_mode) }}<ExternalLink
              /></a>
              <RouterLink
                v-else
                class="link"
                :to="
                  appPath(row.jira_url) ||
                  dir(row) +
                    '?tab=delivery&issue=' +
                    encodeURIComponent(row.issue_id)
                "
                @click.stop
                >{{ s.issueLabel(row.jira_key, row.jira_mode) }}</RouterLink
              >
              <small v-if="row.jira_version !== row.version"
                >{{ t("舊版本", "Earlier") }} v{{ row.jira_version }}</small
              >
            </template>
            <template v-else-if="k === 'number'">{{
              numberId(row.number)
            }}</template>
            <template v-else-if="k === 'status' || k === 'priority'"
              ><Badge :value="row[k]"
            /></template>
            <template
              v-else-if="k === 'owner' || (k === 'assignee' && row.assignee)"
              ><div class="row">
                <i class="avatar" :class="{ peach: row[k][0] === 'M' }">{{
                  initials(row[k])
                }}</i>{{ row[k] }}
              </div></template
            >
            <template v-else-if="k === 'jira_status'"
              ><ProgressPill
                v-if="row.stage"
                kind="stage"
                :value="row.stage"
                :text="row.jira_status"
              /><span v-else class="muted">{{
                row.issue_id
                  ? t("待同步", "Pending")
                  : t("尚未建單", "Unlinked")
              }}</span></template
            >
            <template v-else-if="k === 'risk'"
              ><ProgressPill kind="risk" :value="row.risk"
            /></template>
            <template v-else-if="k === 'due_date' && row.due_date"
              ><span :class="{ red: row.overdue_days }">{{ row.due_date }}</span
              ><small
                v-if="row.overdue_days && !visible.includes('overdue_days')"
                class="red"
                >{{
                  t(
                    "逾期 " + row.overdue_days + " 天",
                    row.overdue_days + " days late",
                  )
                }}</small
              ></template
            >
            <template v-else-if="k === 'overdue_days' && row.issue_id"
              ><b :class="{ red: row.overdue_days }">{{
                row.overdue_days
              }}</b></template
            >
            <template v-else-if="k === 'sync_state' && row.issue_id"
              ><ProgressPill kind="sync" :value="row.sync_state" /><small
                v-if="!visible.includes('last_synced_at')"
                >{{ stamp(row.last_synced_at, true) }}</small
              ></template
            >
            <template v-else-if="k === 'last_synced_at'">{{
              stamp(row[k])
            }}</template>
            <template v-else-if="k === 'created_at' || k === 'updated_at'">{{
              date(row[k])
            }}</template>
            <template v-else>{{ row[k] || "—" }}</template>
          </td>
          <td class="gridTools">
            <div class="row">
              <button
                v-if="
                  s.canEdit &&
                  row.issue_id &&
                  s.me?.jira_enabled &&
                  (row.jira_mode === 'Mock' || s.me.jira_read_enabled)
                "
                class="ghost"
                :title="t('同步工單', 'Sync issue')"
                :aria-label="
                  'Sync ' + s.issueLabel(row.jira_key, row.jira_mode)
                "
                :disabled="!!working"
                @click.stop="sync(row)"
              >
                <RefreshCw :class="{ spin: working === row.id }" />
              </button>
              <button
                class="ghost"
                :aria-label="'Details ' + numberId(row.number)"
                :title="t('快速檢視', 'Quick view')"
                @click.stop="show(row)"
              >
                <PanelRightOpen />
              </button>
            </div>
          </td>
        </tr>
      </tbody>
    </table>
  </div>
  <Modal
    v-if="customize"
    :title="t('顯示欄位', 'Visible columns')"
    @close="customize = false"
  >
    <p class="muted row">
      <Columns3 />{{
        t(
          "自動保存此帳號在本機的欄位偏好。",
          "Preferences are saved per account on this device.",
        )
      }}
    </p>
    <div class="columnPicker">
      <label v-for="[k, cn, en] in deliveryColumns" :key="k" class="row"
        ><input
          v-model="visible"
          :value="k"
          type="checkbox"
          :disabled="k === 'title'"
        />{{ t(cn, en) }}</label
      >
    </div>
    <div class="actions">
      <button @click="visible = [...defaults]">
        {{ t("還原預設", "Restore defaults") }}</button><button
        class="primary"
        @click="customize = false"
      >
        {{ t("完成", "Done") }}
      </button>
    </div>
  </Modal>
  <Modal
    v-if="drawer"
    class="deliveryDrawer"
    :title="numberId(drawer.number) + ' · ' + t('快速檢視', 'Quick view')"
    @close="drawer = undefined"
  >
    <h2>{{ drawer.title }}</h2>
    <div class="row between wrap my-3">
      <Badge :value="drawer.status" /><RouterLink
        class="link row"
        :to="dir(drawer) + '?tab=overview'"
        >{{ t("完整需求", "Open requirement") }}<ChevronRight
      /></RouterLink>
    </div>
    <div class="muted mb-4">
      {{ drawer.customer }} · {{ drawer.owner }} · {{ s.tr(drawer.priority) }}
    </div>
    <DeliveryPanel :rid="drawer.id" compact @synced="emit('refresh')" />
  </Modal>
</template>
