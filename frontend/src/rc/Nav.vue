<script setup lang="ts">
import { computed } from "vue";
import { useRoute } from "vue-router";
import { useStore } from "../store";
import { primary } from "./nav";
const s = useStore(),
  { t } = s,
  route = useRoute();
const active = computed(() => {
  const path = "/" + route.path.split("/")[1];
  if (path === "/new") return "/requirements";
  if (
    [
      "/github",
      "/ci",
      "/tasks",
      "/risks",
      "/jira",
      "/uat",
      "/sit",
      "/tests",
      "/defects",
      "/trace",
    ].includes(path)
  )
    return "/projects";
  if (path === "/impact" || path === "/crm") return "/requirements";
  return path;
});
</script>
<template>
  <nav class="rcNav focusNav" :aria-label="t('主要功能', 'Main navigation')">
    <RouterLink
      v-for="[to, zh, en, icon] in primary"
      :to="to"
      :key="to"
      :title="t(zh, en)"
      :aria-label="t(zh, en)"
      :class="{ selected: to === active }"
      ><component :is="icon" /><span>{{ t(zh, en) }}</span></RouterLink
    >
  </nav>
</template>
