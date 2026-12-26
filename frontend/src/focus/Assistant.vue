<script setup lang="ts">
import BedrockAdvice from "../focus/BedrockAdvice.vue";
import { computed, ref, watch } from "vue";
import { useRoute } from "vue-router";
import { stamp } from "../delivery";
import Modal from "../Modal.vue";
import { useStore, type Data } from "../store";
import CopilotTools from "./CopilotTools.vue";
defineProps<{ weekly: boolean }>();
const emit = defineEmits(["close"]);
const tools = ref<InstanceType<typeof CopilotTools>>();
function close() {
  if (tools.value?.leaveDraft() !== false) emit("close");
}
const s = useStore(),
  { t } = s,
  route = useRoute(),
  rid = computed(() => String(route.params.id || route.query.rid || "")),
  project = computed(() => String(route.query.project || "")),
  q = ref(""),
  answer = ref<Data>(),
  live = ref(false),
  asking = ref(false);
const model = ref<InstanceType<typeof BedrockAdvice>>();
let revision = 0;
function clearAnswer() {
  revision++;
  model.value?.reset();
  answer.value = undefined;
}
watch([q, rid, project, () => s.en], clearAnswer, { flush: "sync" });
async function ask() {
  if (!q.value.trim() || asking.value) return;
  if (tools.value?.resetForQuestion() === false) return;
  model.value?.reset();
  const id = ++revision;
  asking.value = true;
  answer.value = undefined;
  try {
    const useModel = live.value && s.canEdit;
    live.value = false;
    const response = await s.api("/copilot", "POST", {
      question: q.value.trim(),
      rid: rid.value || null,
      project: project.value || null,
      en: s.en,
      use_model: useModel,
      tool: null,
    });
    if (id === revision) answer.value = response;
  } catch {
    if (id !== revision) return;
    answer.value = {
      conclusion: t(
        "無法讀取，請稍後再試。",
        "Unable to read records. Retry later.",
      ),
    };
  } finally {
    asking.value = false;
  }
}
</script>
<template>
  <Modal
    class="aiDrawer"
    :title="
      weekly ? t('專案週報', 'Weekly report') : t('AI 助手', 'AI Assistant')
    "
    @close="close"
  >
    <div class="col">
      <small v-if="!s.me?.owner_bedrock"
        >{{ project }}
        {{
          t(
            "依工作區資料整理 · 規則摘要",
            "Workspace data · Rule-based summary",
          )
        }}</small
      >
      <CopilotTools
        compact
        ref="tools"
        v-if="weekly"
        :rid="rid"
        :project="project"
        weekly
      />
      <form
        v-if="!weekly"
        class="col"
        @submit.prevent="s.me?.owner_bedrock ? model?.prepare() : ask()"
      >
        <input
          v-model="q"
          maxlength="500"
          :placeholder="t('例如，哪些任務被卡住？', 'Which tasks are blocked?')"
          aria-label="Ask assistant"
          required
        />
        <div class="evidencePrompts" v-if="!rid && !q.trim()">
          <button
            type="button"
            v-for="question in [
              t('誰有跨案交期重疊？', 'Who has overlapping deadlines?'),
              t('哪個專案最可能延期？', 'Which projects are likely to slip?'),
              t(
                '哪些需求開發完成但不能發布？',
                'Which completed requests cannot release?',
              ),
              t('本週該向主管報告什麼？', 'Prepare a weekly summary'),
            ]"
            :key="question"
            @click="
              q = question;
              ask();
            "
          >
            {{ question }}
          </button>
        </div>
        <label v-if="s.me?.copilot_model && s.canEdit"
          ><input type="checkbox" v-model="live" />{{
            t(
              "同意由外部模型挑選查詢工具",
              "Allow model to route this question",
            )
          }}</label
        >
        <BedrockAdvice
          ref="model"
          primary
          :label="t('詢問 Bedrock', 'Ask Bedrock')"
          :request="{
            kind: 'assistant',
            question: q.trim(),
            rid: rid || null,
            project: project || null,
          }"
          :disabled="!q.trim() || asking"
          @start="answer = undefined"
        />
        <button
          type="button"
          :class="{ primary: !s.me?.owner_bedrock }"
          @click="ask"
          :disabled="asking"
        >
          {{
            asking
              ? t("查詢中…", "Checking…")
              : s.me?.owner_bedrock
                ? t("只查工作區資料", "Search workspace only")
                : t("提問", "Ask")
          }}
        </button>
      </form>
      <section v-if="answer" aria-live="polite">
        <h3>{{ answer.conclusion }}</h3>
        <p>{{ answer.action }}</p>
        <p v-if="answer.missing">{{ answer.missing }}</p>
        <p v-for="(x, i) of answer.sources" :key="i">
          <RouterLink
            v-if="/^\/(tasks|uat|projects|requirements)([/?]|$)/.test(x.url)"
            :to="x.url"
            >{{ x.label }} →</RouterLink
          >
          <a v-else :href="x.url" target="_blank" rel="noopener"
            >{{ x.label }} ↗</a
          >
          {{ x.detail }}
        </p>
        <small v-if="answer.updated"
          >{{ t("資料更新", "Updated") }} · {{ stamp(answer.updated) }}</small
        >
      </section>
      <CopilotTools
        compact
        ref="tools"
        v-if="!weekly"
        @select="clearAnswer"
        :rid="rid"
        :project="project"
      />
    </div>
  </Modal>
</template>
<style>
.evidencePrompts {
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
}
.evidencePrompts button {
  font-size: 13px;
  white-space: normal;
  text-align: left;
}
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
