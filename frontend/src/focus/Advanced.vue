<script setup lang="ts">
import { ref } from "vue";
import { useStore } from "../store";
import { allowed, menu, groups, primary } from "../rc/nav";
import { ChevronRight } from "lucide-vue-next";
const s = useStore(),
  { t } = s;
const query = ref("");
const featured = ["/settings", "/meetings", "/reports"];
const more = ref(s.me?.slug === "workday");
function matches(path: string, cn: string, en: string) {
  const term = query.value.trim().toLowerCase();
  const text = [cn, en, ...(notes[path] || [])].join(" ").toLowerCase();
  if (["uat", "sit", "ci", "api", "ai", "pr"].includes(term))
    return text.split(/[^a-z0-9]+/).includes(term);
  return text.includes(term);
}
function tools(group: number) {
  return menu.filter(
    (x) =>
      x[4] === group &&
      x[0] !== "/advanced" &&
      (query.value.trim() !== "" ||
        ((more.value || featured.includes(x[0])) && !primary.includes(x))) &&
      matches(x[0], x[1], x[2]) &&
      allowed(x[0], s.me!.role, !!s.me?.demo),
  );
}
const notes: Record<string, string[]> = {
  "/settings": ["API 設定、服務連線", "API settings and connections"],
  "/tasks": ["任務看板與負責人", "Task board and assignments"],
  "/meetings": ["會議紀錄、決議與待辦", "Minutes and action items"],
  "/ci": ["自動建置與測試", "Builds, pipelines and tests"],
  "/trace": ["需求、程式與驗收的關聯", "RTM and evidence"],
  "/tests": ["驗收條件與測試案例", "Test cases and coverage"],
  "/defects": ["問題追蹤與複測", "Bugs and retesting"],
  "/impact": ["規格差異與影響範圍", "Version changes"],
  "/knowledge": ["搜尋文件與規格", "Confluence and specs"],
  "/github": ["提交、PR 與儲存庫", "Pull requests and commits"],
  "/integrations": [
    "外部系統狀態與最新動態",
    "External system status and updates",
  ],
  "/jira": ["同步紀錄與狀態", "Sync history and status"],
  "/reports": [
    "專案與交付報表、AI 用量與成本、週報",
    "Project reports, AI usage, costs and weekly reports",
  ],
  "/users": ["邀請與權限", "Invitations and permissions"],
  "/demo": ["管理工作區內容與副本", "Manage workspace content and copies"],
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
  <button
    v-if="!query.trim()"
    class="ghost link"
    :aria-expanded="more"
    @click="more = !more"
  >
    {{
      more
        ? t("只看常用功能", "Common tools only")
        : t("查看所有工具", "All tools")
    }}
  </button>
  <p
    v-if="query.trim() && !groups.some((_, i) => tools(i).length)"
    class="muted"
  >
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
