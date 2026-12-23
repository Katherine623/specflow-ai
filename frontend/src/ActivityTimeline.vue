<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { History, RefreshCw, Layers, FileText } from "lucide-vue-next";
import { useStore, type Data } from "./store";
import { analysisReason, term, stamp, timeline } from "./delivery";
const props = defineProps<{ rid: string }>();
const s = useStore(),
  { t } = s;
const activity = ref<Data[]>([]),
  changes = ref<Data[]>([]),
  loading = ref(false),
  error = ref("");
const list = computed(() => timeline(activity.value, changes.value));
async function load() {
  loading.value = true;
  error.value = "";
  const path = "/requirements/" + props.rid;
  try {
    const [doc, delivery] = await Promise.all([
      s.api(path),
      s.api(path + "/delivery"),
    ]);
    activity.value = doc.events;
    changes.value = delivery.history;
  } catch {
    error.value = s.error;
  } finally {
    loading.value = false;
  }
}
onMounted(load);
</script>
<template>
  <section class="panel pad timeline">
    <header class="row between">
      <h2 class="row"><History />{{ t("活動時間軸", "Activity timeline") }}</h2>
      <button :disabled="loading" @click="load">
        <RefreshCw :class="{ spin: loading }" />{{ t("重新整理", "Refresh") }}
      </button>
    </header>
    <p v-if="error" class="warn">{{ error }}</p>
    <div v-if="!list.length" class="empty">
      {{ loading ? t("載入中", "Loading") : t("尚無活動", "No activity") }}
    </div>
    <ol v-else>
      <li v-for="(ev, n) in list" :key="n">
        <i><Layers v-if="ev.type === 'jira'" /><FileText v-else /></i>
        <div v-if="ev.type === 'jira'">
          <b
            >{{ s.issueLabel(ev.key) }} ·
            {{ ev.previous ? s.enumLabel(ev.previous) : "—" }} →
            {{ s.enumLabel(ev.status) }}</b
          ><small
            >v{{ ev.number }} · {{ ev.name || term(ev.trigger, s.en) }} ·
            {{ t("遠端更新", "Jira updated") }}
            {{ stamp(ev.remote_updated_at) }}</small
          >
        </div>
        <div v-else>
          <b
            >{{
              ev.action === "reconcile"
                ? t("建單對帳", "Issue creation reconciliation")
                : term(ev.action, s.en)
            }}
            {{ s.issueLabel(ev.details?.key) }}</b
          >
          <small
            >{{ ev.name }}
            <template v-if="ev.details?.version"
              >· v{{ ev.details.version }}</template
            >
            <template v-if="ev.details?.mode"
              >· {{ s.modeLabel(ev.details.mode) }}</template
            ><template
              v-if="ev.action === 'analysis-failed' && ev.details?.error"
              >· {{ analysisReason(ev.details.error, s.en) }}</template
            ></small
          >
        </div>
        <time>{{ stamp(ev.created_at) }}</time>
      </li>
    </ol>
  </section>
</template>
