<script setup lang="ts">
import { ref, onMounted, computed, watch } from "vue";
import { useRoute, useRouter, onBeforeRouteLeave } from "vue-router";
import {
  Sparkles,
  Save,
  BookOpen,
  Eraser,
  ChevronRight,
} from "lucide-vue-next";
import { useStore, blank, valid, type Data } from "./store";
import Fields from "./Fields.vue";
import Modal from "./Modal.vue";
const s = useStore(),
  { t } = s,
  router = useRouter(),
  project = useRoute().query.project,
  form = ref({
    ...blank(),
    project: typeof project === "string" ? project : "",
  }),
  examples = ref<Data[]>([]),
  modal = ref(""),
  saved = ref(false),
  projects = ref<string[]>([]);
let lastSuggestion = "";
watch(
  () => form.value.original,
  (value) => {
    if (!form.value.title.trim() || form.value.title === lastSuggestion) {
      lastSuggestion =
        value
          .trim()
          .replace(/^(主旨|subject)[:：]\s*/i, "")
          .split(/[。！？\n]/)
          .find((line) => line.trim())
          ?.trim()
          .slice(0, 64) || value.trim().slice(0, 64);
      form.value.title = lastSuggestion;
    }
  },
);
const dirty = computed(
  () =>
    JSON.stringify(form.value) !==
    JSON.stringify({
      ...blank(),
      project: typeof project === "string" ? project : "",
    }),
);
onBeforeRouteLeave(
  () =>
    saved.value ||
    !dirty.value ||
    confirm(t("放棄未儲存的需求？", "Discard unsaved changes?")),
);
onMounted(async () => {
  if (!s.canEdit) return;
  if (s.me?.demo) examples.value = await s.api("/examples");
  try {
    projects.value = (await s.api("/briefing")).projects.map(
      (p: Data) => p.name,
    );
  } catch {
    /*無法載入建議時仍可輸入專案*/
  }
});
function load(x: Data) {
  form.value = {
    ...blank(),
    title: x.title,
    customer: x.customer,
    project: x.project,
    original: x.original,
    source: x.source,
  };
  modal.value = "";
}
async function submit(analyze: boolean) {
  if (s.busy || !valid(form.value)) return;
  const paid = s.me?.owner_bedrock === true;
  if (analyze && paid && !confirm(s.inferenceNotice)) return;
  const doc = await s.api("/requirements", "POST", {
    ...form.value,
    delivery: form.value.delivery || null,
  });
  saved.value = true;
  const path = "/requirements/" + doc.id;
  if (analyze) {
    try {
      await s.api(path + "/analyze", "POST", {
        revision: doc.revision,
        ...(paid ? { confirm_bedrock: true } : {}),
      });
    } finally {
      await router.push(path);
    }
  } else {
    await router.push(path);
    s.success(t("已儲存草稿", "Draft saved"));
  }
}
</script>
<template>
  <div v-if="s.canEdit" class="formpage">
    <div class="pageHead row between">
      <div>
        <h1>{{ t("新增需求", "New request") }}</h1>
        <p>
          {{
            t(
              "輸入客戶原文，標題會自動帶入。",
              "The title is filled in from the request.",
            )
          }}
        </p>
      </div>
      <button v-if="s.me?.demo" @click="modal = 'examples'">
        <BookOpen />{{ t("套用需求範本", "Use template") }}
      </button>
    </div>
    <form class="panel pad" @submit.prevent="submit(true)">
      <div class="sourceSwitch">
        <button
          type="button"
          :aria-pressed="form.source !== 'Email'"
          @click="form.source = 'Internal Request'"
        >
          {{ t("手動輸入", "Type a request") }}
        </button>
        <button
          type="button"
          :aria-pressed="form.source === 'Email'"
          @click="form.source = 'Email'"
        >
          {{ t("貼上客戶 Email", "Paste email") }}
        </button>
        <RouterLink v-if="s.me?.providers?.SALESFORCE" to="/crm">{{
          t("匯入 Salesforce 案件", "Import Salesforce case")
        }}</RouterLink>
      </div>
      <Fields compact :projects="projects" v-model="form" />
      <small class="formNote" v-if="s.me?.owner_bedrock">{{
        t(
          "Amazon Bedrock · 按用量計費。儲存草稿不會送出分析。",
          "Amazon Bedrock · Pay per use. Saving drafts does not run analysis.",
        )
      }}</small>
      <small class="formNote" v-if="s.me?.ai === 'Mock'">{{
        t(
          "分析草稿由 SpecFlow 規則引擎產生，請核對後再核准。",
          "Drafts come from the SpecFlow rules engine. Review before approval.",
        )
      }}</small>
      <footer class="row between">
        <button
          type="button"
          class="ghost"
          :disabled="!dirty || !!s.busy"
          @click="modal = 'clear'"
        >
          <Eraser />{{ t("清除", "Clear") }}
        </button>
        <div class="row wrap">
          <button
            type="button"
            :disabled="!valid(form) || !!s.busy"
            @click="submit(false)"
          >
            <Save />{{ t("儲存草稿", "Save draft") }}</button
          ><button class="primary" :disabled="!valid(form) || !!s.busy">
            <Sparkles />{{
              s.busy
                ? t("處理中…", "Processing…")
                : t("AI 分析需求", "Analyze with AI")
            }}
          </button>
        </div>
      </footer>
    </form>
    <Modal
      v-if="modal === 'examples'"
      :title="t('選擇需求範本', 'Choose a template')"
      @close="modal = ''"
      ><p v-if="dirty" class="warn">
        {{
          t(
            "套用範本會取代目前輸入的內容。",
            "Applying a template replaces your current entries.",
          )
        }}
      </p>
      <button
        v-for="(x, i) in examples"
        :key="i"
        class="option"
        @click="load(x)"
      >
        {{ i + 1 }}. {{ x.title }} · {{ x.customer }}<ChevronRight /></button
    ></Modal>
    <Modal
      v-if="modal === 'clear'"
      :title="t('清除輸入內容？', 'Clear all fields?')"
      @close="modal = ''"
      ><div class="actions">
        <button @click="modal = ''">{{ t("取消", "Cancel") }}</button><button
          class="primary"
          @click="
            form = blank();
            modal = '';
          "
        >
          {{ t("確認清除", "Clear all") }}
        </button>
      </div></Modal
    >
  </div>
  <p v-else>{{ t("此角色僅可檢視需求。", "Read-only access.") }}</p>
</template>
