<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from "vue";
import { fieldName, previewText } from "./advicePreview";
import { Sparkles } from "lucide-vue-next";
import { useStore, type Data } from "../store";

const props = defineProps<{
  request: Data;
  label: string;
  disabled?: boolean;
  applyLabel?: string;
  primary?: boolean;
}>();
const emit = defineEmits<{ apply: [data: Data]; start: [] }>();
const s = useStore(),
  { t } = s;
const preview = ref<Data>(),
  answer = ref<Data>(),
  busy = ref(false),
  error = ref("");
const source = computed(() => JSON.stringify({ ...props.request, en: s.en }));
let revision = 0;
function reset() {
  revision++;
  busy.value = false;
  error.value = "";
  preview.value = answer.value = undefined;
}
watch([source, () => s.me?.id, () => s.me?.owner_bedrock], reset);
onBeforeUnmount(reset);

async function prepare() {
  if (!s.me?.owner_bedrock || props.disabled || busy.value || preview.value)
    return;
  reset();
  const ticket = revision;
  busy.value = true;
  try {
    const data = await s.api(
      "/advice/preview",
      "POST",
      JSON.parse(source.value),
    );
    if (ticket === revision) preview.value = data;
  } catch {
    if (ticket === revision)
      error.value = t(
        "無法準備摘要，請核對資料與選取範圍。尚未送至 Bedrock。",
        "Check your selection. Nothing was sent to Bedrock.",
      );
  } finally {
    if (ticket === revision) busy.value = false;
  }
}
defineExpose({ prepare, reset });
async function confirm() {
  if (!preview.value || busy.value || props.disabled) return;
  const ticket = revision,
    url = "/advice/" + preview.value.id;
  preview.value = undefined;
  busy.value = true;
  emit("start");
  try {
    await s.api(url + "/confirm", "POST", { confirm_bedrock: true });
    for (let i = 0; i < 65 && ticket === revision; i++) {
      await new Promise((resolve) =>
        window.setTimeout(resolve, i < 4 ? 950 : 2100),
      );
      if (ticket !== revision) return;
      const data = await s.api(url);
      if (ticket !== revision) return;
      if (data.state === "done" && data.result) {
        answer.value = data.result;
        return;
      }
      if (data.state === "failed") break;
    }
    throw new Error();
  } catch {
    if (ticket === revision)
      error.value = t(
        "未取得 Bedrock 結果。原資料已保留，本次可能已計費，系統不會自動重送。",
        "No Bedrock result. Your data is unchanged. Charges may apply. No automatic retry.",
      );
  } finally {
    if (ticket === revision) busy.value = false;
  }
}
function apply() {
  if (!answer.value || props.disabled) return;
  emit("apply", answer.value);
}
</script>
<template>
  <div v-if="s.me?.owner_bedrock" class="modelAdvice" :aria-busy="busy">
    <button
      v-if="!preview"
      type="button"
      :disabled="disabled || busy"
      :class="{ primary }"
      @click="prepare"
    >
      <Sparkles />{{ busy ? t("處理中…", "Working…") : label }}
    </button>
    <section v-if="preview" class="modelReview">
      <strong>{{
        t(
          "確認送至東京 Amazon Bedrock",
          "Review before sending to Amazon Bedrock in Tokyo",
        )
      }}</strong>
      <p>
        {{
          t(
            "按用量計費，無每日次數上限。請核對以下資料，含敏感內容請取消。",
            "Pay per use with no daily request cap. Cancel if the data includes sensitive information.",
          )
        }}
      </p>
      <dl class="previewFields">
        <template v-for="(value, key) in preview.context" :key="key">
          <dt>{{ fieldName(String(key), s.en) }}</dt>
          <dd dir="auto">{{ previewText(value, s.en) }}</dd>
        </template>
      </dl>
      <div class="row wrap">
        <button
          type="button"
          class="primary"
          :disabled="disabled || busy"
          @click="confirm"
        >
          {{ t("確認送出這一次", "Confirm once") }}
        </button>
        <button type="button" @click="reset">{{ t("取消", "Cancel") }}</button>
      </div>
    </section>
    <p v-if="error" class="warn" role="alert">{{ error }}</p>
    <section v-if="answer" class="modelReview" aria-live="polite">
      <strong
        >Amazon Bedrock · {{ t("草稿，請核對", "Draft for review") }}</strong
      >
      <template v-for="(value, key) in answer" :key="key">
        <h4 v-if="key !== 'text'">{{ fieldName(String(key), s.en) }}</h4>
        <pre>{{ value }}</pre>
      </template>
      <button
        v-if="applyLabel"
        type="button"
        :disabled="disabled"
        @click="apply"
      >
        {{ applyLabel }}
      </button>
    </section>
  </div>
</template>
<style scoped>
.modelAdvice {
  min-width: 0;
  max-width: 100%;
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  justify-items: start;
  gap: 8px;
}
.modelReview {
  width: 100%;
  min-width: 0;
  padding: 14px;
  border: 1px solid #d5e1f0;
  background: #f6f9fd;
  border-radius: 10px;
  color: #223450;
}
.previewFields {
  max-height: 34vh;
  overflow: auto;
  padding: 0 8px;
  font-size: 0.93rem;
}
.previewFields dt {
  font-weight: 600;
  margin-top: 8px;
}
.previewFields dd {
  margin: 2px 0 8px;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
  line-height: 1.6;
}
.modelReview pre {
  white-space: pre-wrap;
  overflow-wrap: anywhere;
  max-height: 38vh;
  overflow: auto;
  font: inherit;
  line-height: 1.65;
}
.modelReview p {
  margin: 6px 0;
}
</style>
