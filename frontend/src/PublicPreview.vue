<script setup lang="ts">
import { computed } from "vue";
import { ClipboardList, LockKeyhole } from "lucide-vue-next";
import { useRoute } from "vue-router";
import { useStore } from "./store";
import { menu } from "./rc/nav";

const s = useStore();
const route = useRoute();
const descriptions: Record<string, [string, string]> = {
  "/": [
    "登入後查看你的風險、待辦和進行中的專案。",
    "Sign in to view your risks, priorities and active projects.",
  ],
  "/requirements": [
    "登入後查看需求、版本、變更和驗收條件。",
    "Sign in to view requirements, versions, changes and acceptance criteria.",
  ],
  "/projects": [
    "登入後查看專案、工作、依賴和交付狀態。",
    "Sign in to view projects, work, dependencies and delivery status.",
  ],
  "/new": [
    "登入後建立需求並追蹤交付結果。",
    "Sign in to create requests and track delivery outcomes.",
  ],
};
const page = computed(() => {
  const entry =
    menu.find(([path]) =>
      path === "/" ? route.path === "/" : route.path === path || route.path.startsWith(path + "/"),
    ) || menu[0];
  const description = descriptions[entry[0]] || [
    "登入後查看這個頁面的工作資料。",
    "Sign in to view the work data for this page.",
  ];
  return {
    title: s.t(entry[1], entry[2]),
    description: s.t(description[0], description[1]),
  };
});
const cards = computed(() => [
  s.t("目前資料", "Current data"),
  s.t("需要處理", "Needs attention"),
  s.t("負責人", "Owner"),
  s.t("下一步", "Next action"),
]);
const columns = computed(() => [
  s.t("項目", "Item"),
  s.t("負責人", "Owner"),
  s.t("狀態", "Status"),
  s.t("下一步", "Next action"),
]);
</script>

<template>
  <section class="publicPreviewPage" aria-label="Public empty preview">
    <header class="publicPreviewHead">
      <div>
        <p class="publicPreviewEyebrow">
          {{ s.t("公開頁面", "Public page") }}
        </p>
        <h1>{{ page.title }}</h1>
        <p>{{ page.description }}</p>
      </div>
      <LockKeyhole />
    </header>
    <div class="publicPreviewGrid">
      <div v-for="label in cards" :key="label" class="publicPreviewCard">
        <span>{{ label }}</span>
        <strong>—</strong>
        <small>{{ s.t("登入後顯示", "Shown after sign in") }}</small>
      </div>
    </div>
    <div class="publicPreviewTable" aria-label="Public data preview">
      <div class="publicPreviewRow publicPreviewLabels">
        <span v-for="column in columns" :key="column">{{ column }}</span>
      </div>
      <div v-for="row in 3" :key="row" class="publicPreviewRow">
        <span v-for="column in columns" :key="column">—</span>
      </div>
    </div>
    <div class="publicPreviewEmpty">
      <ClipboardList />
      <strong>{{ s.t("登入後載入工作區資料", "Sign in to load workspace data") }}</strong>
      <p>
        {{
          s.t(
            "頁面可以公開瀏覽；登入後，這些欄位會換成你的實際需求、專案和交付資料。",
            "Pages are public to browse; sign in to replace these placeholders with your requirements, projects and delivery data.",
          )
        }}
      </p>
    </div>
  </section>
</template>

<style scoped>
.publicPreviewPage {
  display: grid;
  gap: 18px;
}
.publicPreviewHead {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 20px;
  padding: 8px 2px;
}
.publicPreviewHead h1 {
  margin: 0;
  font-size: 28px;
}
.publicPreviewHead p {
  color: var(--muted);
  font-size: 14px;
  line-height: 1.65;
  margin-top: 6px;
}
.publicPreviewHead svg {
  color: var(--purple);
  margin-top: 6px;
}
.publicPreviewEyebrow {
  color: var(--purple) !important;
  font-size: 12px !important;
  font-weight: 650;
  margin: 0 !important;
}
.publicPreviewGrid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 14px;
}
.publicPreviewCard,
.publicPreviewEmpty {
  border: 1px solid var(--line);
  border-radius: 14px;
  background: var(--paper);
}
.publicPreviewCard {
  display: grid;
  gap: 7px;
  padding: 18px;
}
.publicPreviewCard span,
.publicPreviewCard small {
  color: var(--muted);
  font-size: 13px;
}
.publicPreviewCard strong {
  color: var(--fig);
  font-size: 30px;
}
.publicPreviewTable {
  display: grid;
  overflow: hidden;
  border: 1px solid var(--line);
  border-radius: 14px;
  background: var(--paper);
}
.publicPreviewRow {
  display: grid;
  grid-template-columns: 1.5fr repeat(3, 1fr);
  min-height: 48px;
  border-top: 1px solid var(--line);
}
.publicPreviewRow:first-child {
  border-top: 0;
}
.publicPreviewRow span {
  display: flex;
  align-items: center;
  min-width: 0;
  padding: 10px 14px;
  border-left: 1px solid var(--line);
  color: var(--muted);
  font-size: 13px;
}
.publicPreviewRow span:first-child {
  border-left: 0;
}
.publicPreviewLabels {
  background: var(--tint);
}
.publicPreviewLabels span {
  color: var(--ink);
  font-weight: 650;
}
.publicPreviewEmpty {
  display: grid;
  justify-items: center;
  gap: 8px;
  padding: 56px 20px;
  text-align: center;
}
.publicPreviewEmpty svg {
  color: var(--positive);
  width: 34px;
  height: 34px;
}
.publicPreviewEmpty strong {
  color: var(--fig);
  font-size: 16px;
}
.publicPreviewEmpty p {
  max-width: 520px;
  color: var(--muted);
  font-size: 13px;
  line-height: 1.6;
}
@media (max-width: 720px) {
  .publicPreviewGrid {
    grid-template-columns: 1fr;
  }
  .publicPreviewTable {
    overflow-x: auto;
  }
  .publicPreviewRow {
    min-width: 580px;
  }
}
</style>
