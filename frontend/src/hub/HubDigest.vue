<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { ChevronRight, Plug } from "lucide-vue-next";
import { useStore } from "../store";
import { stamp } from "../delivery";
import { eventHref, pick, systemName, type Hub } from "./hub";

const s = useStore(),
  { t } = s;
const hub = ref<Hub>();
onMounted(async () => {
  try {
    // 首頁不因整合中心暫時無法使用而跳出錯誤。
    hub.value = await s.api("/hub", "GET", undefined, { quiet: true });
  } catch {
    hub.value = undefined;
  }
});
const latest = computed(() => (hub.value?.events || []).slice(0, 3));
</script>
<template>
  <section
    v-if="hub"
    class="workList hubDigest"
    aria-labelledby="hub-digest-title"
  >
    <header>
      <h2 id="hub-digest-title">{{ t("外部動態", "External updates") }}</h2>
      <RouterLink to="/integrations"
        >{{ t("整合中心", "Integrations") }}<ChevronRight
      /></RouterLink>
    </header>
    <div v-if="!latest.length" class="openSpace">
      <Plug />{{ t("目前沒有新的動態", "No updates yet") }}
    </div>
    <RouterLink
      v-for="e in latest"
      :key="e.id"
      :to="eventHref(e) || '/integrations'"
      class="dayProject hubDigestItem"
    >
      <div>
        <strong>{{ s.displayName(pick(e, "title", s.en)) }}</strong>
      </div>
      <div>
        <small
          >{{ systemName(e.system, hub.systems) }} ·
          <time :datetime="e.at">{{ stamp(e.at) }}</time></small
        >
      </div>
    </RouterLink>
  </section>
</template>
