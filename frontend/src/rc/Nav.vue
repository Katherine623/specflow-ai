<script setup lang="ts">
import { ref, computed, watch } from "vue";
import { ChevronDown, Search } from "lucide-vue-next";
import { useRoute } from "vue-router";
import { useStore } from "../store";
import { groups, menu, allowed } from "./nav";
const s = useStore(),
  { t } = s,
  route = useRoute(),
  query = ref("");
const active = computed(() =>
  menu.find((x) => x[0] === "/" + route.path.split("/")[1]),
);
const expanded = ref(0 as number);
watch(
  active,
  (x) => {
    expanded.value = x?.[4] ?? 0;
    query.value = "";
  },
  { immediate: true },
);
function group(i: number) {
  return menu.filter(
    (x) =>
      x[4] === i &&
      allowed(x[0], s.me!.role, !!s.me?.demo) &&
      (x[1] + x[2]).toLowerCase().includes(query.value.trim().toLowerCase()),
  );
}
</script>
<template>
  <nav class="rcNav">
    <label class="navSearch"
      ><Search /><input
        type="text"
        v-model="query"
        :placeholder="t('搜尋功能', 'Find a page')"
        :aria-label="t('搜尋功能', 'Find a page')"
    /></label>
    <template v-for="([cn, en], i) of groups" :key="i"
      ><div v-if="group(i).length">
        <button
          class="groupHead"
          :aria-expanded="!!query || expanded === i"
          @click="expanded = expanded === i ? -1 : i"
          :title="t(cn, en)"
        >
          <component :is="group(i)[0][3]" /><span>{{ t(cn, en) }}</span
          ><ChevronDown />
        </button>
        <template v-if="query || expanded === i"
          ><RouterLink
            v-for="[to, zh, eng, icon] of group(i)"
            :key="to"
            :aria-label="t(zh, eng)"
            :title="t(zh, eng)"
            :class="{ selected: active?.[0] === to }"
            :to="to"
            ><component :is="icon" /><span>{{ t(zh, eng) }}</span></RouterLink
          ></template
        >
      </div></template
    >
    <p v-if="!groups.some((_, i) => group(i).length)" class="muted">
      {{ t("查無功能", "No matches") }}
    </p>
  </nav>
</template>
