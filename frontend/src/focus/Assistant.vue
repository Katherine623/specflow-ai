<script setup lang="ts">
import { computed, ref } from "vue";
import { useRoute } from "vue-router";
import Modal from "../Modal.vue";
import { useStore, type Data } from "../store";
import CopilotTools from "./CopilotTools.vue";
defineProps<{ weekly: boolean }>();
defineEmits(["close"]);
const s = useStore(),
  { t } = s,
  route = useRoute(),
  rid = computed(() => String(route.params.id || route.query.rid || "")),
  project = computed(() => String(route.query.project || "")),
  q = ref(""),
  answer = ref<Data>(),
  live = ref(false);
async function ask() {
  if (!q.value.trim()) return;
  answer.value = undefined;
  try {
    answer.value = await s.api("/copilot", "POST", {
      question: q.value.trim(),
      rid: rid.value || null,
      project: project.value || null,
      en: s.en,
      use_model: live.value,
      tool: null,
    });
  } catch {
    answer.value = {
      conclusion: t(
        "無法讀取，請稍後再試。",
        "Unable to read records. Retry later.",
      ),
    };
  }
}
</script>
<template>
  <Modal
    class="aiDrawer"
    :title="t('AI 助手', 'AI Assistant')"
    @close="$emit('close')"
  >
    <div class="col">
      <small
        >{{ project }}
        {{
          t(
            "依工作區資料整理 · 規則摘要",
            "Workspace data · Rule-based summary",
          )
        }}</small
      >
      <CopilotTools :rid="rid" :project="project" :weekly="weekly" />
      <form class="col" @submit.prevent="ask">
        <input
          v-model="q"
          maxlength="500"
          :placeholder="t('想了解什麼？', 'Ask about your work')"
          aria-label="Ask assistant"
          required
        />
        <label v-if="s.me?.copilot_model"
          ><input type="checkbox" v-model="live" />{{
            t(
              "同意由外部模型挑選查詢工具",
              "Allow model to route this question",
            )
          }}</label
        >
        <button class="primary" :disabled="!!s.busy">
          {{ t("提問", "Ask") }}
        </button>
      </form>
      <section v-if="answer" aria-live="polite">
        <h3>{{ answer.conclusion }}</h3>
        <p>{{ answer.action }}</p>
        <p>{{ answer.missing }}</p>
        <p v-for="(x, i) of answer.sources" :key="i">
          <a :href="x.url" target="_blank" rel="noopener">{{ x.label }} ↗</a>
          {{ x.detail }}
        </p>
        <small>{{ answer.updated }}</small>
      </section>
      <RouterLink to="/copilot"
        >{{ t("進階查詢", "More queries") }} →</RouterLink
      >
    </div>
  </Modal>
</template>
<style>
dialog.aiDrawer {
  margin: 0 0 0 auto;
  height: 100dvh;
  max-height: 100dvh;
  width: min(620px, 100vw);
  max-width: 100vw;
  border-radius: 16px 0 0 16px;
  overflow-y: auto;
  overflow-wrap: anywhere;
}
.aiDrawer .copilotActions {
  display: flex;
  flex-wrap: wrap;
}
.accountNav {
  margin: 16px 0;
}
.accountNav a {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 5px;
}
button.assistantToggle {
  color: var(--purple);
  font-weight: 600;
}
@media (max-width: 900px) {
  .assistantToggle span {
    display: none !important;
  }
}
@media (max-width: 550px) {
  .top strong,
  .top .divider {
    display: none;
  }
  .top .tools {
    gap: 3px;
  }
  .top .tools button {
    padding-inline: 5px;
  }
}
</style>
