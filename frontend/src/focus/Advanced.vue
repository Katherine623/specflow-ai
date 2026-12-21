<script setup lang="ts">
import { ref } from "vue";
import { useStore } from "../store";
import { allowed, menu, groups, primary } from "../rc/nav";
import { ChevronRight } from "lucide-vue-next";
const s = useStore(),
  { t } = s;
const query = ref("");
const featured = [
  "/tasks",
  "/risks",
  "/reports",
  "/trace",
  "/uat",
  "/demo",
  "/settings",
];
function tools(group: number) {
  return menu.filter(
    (x) =>
      x[4] === group &&
      !primary.includes(x) &&
      !["/advanced", "/new"].includes(x[0]) &&
      featured.includes(x[0]) &&
      (x[1] + x[2] + (notes[x[0]] || []).join(" "))
        .toLowerCase()
        .includes(query.value.trim().toLowerCase()) &&
      allowed(x[0], s.me!.role, !!s.me?.demo),
  );
}
const notes: Record<string, string[]> = {
  "/settings": ["API 設定、服務連線", "API settings and connections"],
  "/integrations": ["Webhook、外部服務", "Webhooks and external services"],
  "/jira": ["同步紀錄與狀態", "Sync history and status"],
  "/reports": ["AI 用量與成本、週報", "AI usage, costs and reports"],
  "/users": ["邀請與權限", "Invitations and permissions"],
  "/demo": ["管理模擬資料與工作區副本", "Manage sample data and copies"],
};
</script>
<template>
  <div class="pageHead">
    <h1>{{ t("設定與進階功能", "Settings & more") }}</h1>
    <p>{{ s.me?.org }} · {{ s.me?.role }}</p>
  </div>
  <label class="toolSearch"
    ><input
      type="search"
      v-model="query"
      :placeholder="t('搜尋功能', 'Find a page')"
      :aria-label="t('搜尋功能', 'Find a page')"
  /></label>
  <p v-if="query && !groups.some((_, i) => tools(i).length)" class="muted">
    {{ t("查無功能", "No matches") }}
  </p>
  <div class="moreGrid">
    <template v-for="i in [5, 0, 2, 3, 1, 4]" :key="i">
      <section class="panel" v-if="tools(i).length">
        <h2>{{ t(groups[i][0], groups[i][1]) }}</h2>
        <RouterLink
          v-for="[path, cn, en, icon] in tools(i)"
          :key="path"
          :to="path"
        >
          <component :is="icon" /><span
            >{{ t(cn, en)
            }}<small v-if="notes[path]">{{
              notes[path][Number(s.en)]
            }}</small></span
          ><ChevronRight
        /></RouterLink>
      </section>
    </template>
  </div>
</template>
