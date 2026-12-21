<script setup lang="ts">
import { computed } from "vue";
import { ClipboardList, LockKeyhole } from "lucide-vue-next";
import { useRoute } from "vue-router";
import { useStore } from "./store";

const s = useStore();
const route = useRoute();
const page = computed(() => {
  const path = route.path;
  if (path === "/") {
    return {
      title: s.t("工作總覽", "Work overview"),
      description: s.t(
        "登入後查看你的風險、待辦和進行中的專案。",
        "Sign in to view your risks, priorities and active projects.",
      ),
    };
  }
  if (path.startsWith("/requirements")) {
    return {
      title: s.t("需求管理", "Requirements"),
      description: s.t(
        "登入後查看需求、版本、變更和驗收條件。",
        "Sign in to view requirements, versions, changes and acceptance criteria.",
      ),
    };
  }
  if (path.startsWith("/projects")) {
    return {
      title: s.t("專案追蹤", "Project tracking"),
      description: s.t(
        "登入後查看專案、工作、依賴和交付狀態。",
        "Sign in to view projects, work, dependencies and delivery status.",
      ),
    };
  }
  return {
    title: s.t("SpecFlow AI 工作區", "SpecFlow AI workspace"),
    description: s.t(
      "登入後查看這個頁面的工作資料。",
      "Sign in to view the work data for this page.",
    ),
  };
});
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
      <div v-for="label in [
        s.t('目前資料', 'Current data'),
        s.t('需要處理', 'Needs attention'),
        s.t('下一步', 'Next action'),
      ]" :key="label" class="publicPreviewCard">
        <span>{{ label }}</span>
        <strong>—</strong>
        <small>{{ s.t("登入後顯示", "Shown after sign in") }}</small>
      </div>
    </div>
    <div class="publicPreviewEmpty">
      <ClipboardList />
      <strong>{{ s.t("目前沒有公開資料", "No public data") }}</strong>
      <p>
        {{
          s.t(
            "這個頁面可以公開查看，但工作區資料只提供給登入使用者。",
            "This page is public, but workspace data is available only after sign in.",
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
}
</style>
