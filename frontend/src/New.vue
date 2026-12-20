<script setup lang="ts">
import { ref, onMounted, computed } from "vue";
import { useRouter, onBeforeRouteLeave } from "vue-router";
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
  form = ref(blank()),
  examples = ref<Data[]>([]),
  modal = ref(""),
  saved = ref(false);
const dirty = computed(
  () => JSON.stringify(form.value) !== JSON.stringify(blank()),
);
onBeforeRouteLeave(
  () =>
    saved.value ||
    !dirty.value ||
    confirm(t("放棄未儲存的需求？", "Discard unsaved changes?")),
);
onMounted(async () => {
  if (s.me?.demo) examples.value = await s.api("/examples");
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
  const doc = await s.api("/requirements", "POST", {
    ...form.value,
    delivery: form.value.delivery || null,
  });
  saved.value = true;
  const path = "/requirements/" + doc.id;
  if (analyze) {
    try {
      await s.api(path + "/analyze", "POST", { revision: doc.revision });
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
              "整理客戶原始需求，交由 AI 產生可審核的草稿。",
              "Capture the source, then generate a reviewable draft.",
            )
          }}
        </p>
      </div>
      <button v-if="s.me?.demo" @click="modal = 'examples'">
        <BookOpen />{{ t("載入範例", "Load example") }}
      </button>
    </div>
    <form class="panel pad" @submit.prevent="submit(true)">
      <Fields v-model="form" />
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
                : t("AI 分析", "Analyze with AI")
            }}
          </button>
        </div>
      </footer>
    </form>
    <Modal
      v-if="modal === 'examples'"
      :title="t('選擇示範案例', 'Choose an example')"
      @close="modal = ''"
      ><p v-if="dirty" class="warn">
        {{
          t(
            "選擇範例將取代目前內容。",
            "Choosing a sample replaces current inputs.",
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
