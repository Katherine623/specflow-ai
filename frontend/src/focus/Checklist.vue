<script setup lang="ts">
import { ref } from "vue";
import { useStore, type Data } from "../store";
import { stamp } from "../delivery";
const props = defineProps<{ rid: string }>(),
  s = useStore(),
  { t } = s,
  doc = ref<Data>(),
  path = "/checklist/" + props.rid,
  failed = ref(false);
const states: Record<string, string[]> = {
  pending: ["待驗收", "Pending"],
  passed: ["通過", "Passed"],
  failed: ["未通過", "Failed"],
  retest: ["需要重新驗收", "Retest"],
};
async function load() {
  try {
    failed.value = false;
    doc.value = await s.api(path);
  } catch {
    failed.value = true;
  }
}
async function mark(x: Data) {
  try {
    await s.api(path, "POST", {
      version_id: doc.value!.version_id,
      code: x.code,
      ordinal: x.history[0]?.ordinal || 0,
      state: x.state,
      comment: x.comment || "",
      reason: x.reason || "",
      evidence: x.evidence || "",
    });
    await load();
    s.success(t("已記錄人工驗收", "Check saved"));
  } catch {
    failed.value = true;
  }
}
</script>
<template>
  <details
    class="acList"
    @toggle="($event.target as HTMLDetailsElement).open && load()"
  >
    <summary>{{ t("驗收清單", "Acceptance checklist") }}</summary>
    <button v-if="failed" @click="load">{{ t("重新整理", "Refresh") }}</button>
    <div v-else-if="doc" class="col">
      <p>
        v{{ doc.version }} →
        {{ s.issueLabel(doc.jira) || t("尚無工單", "No issue") }} ·
        {{ s.tr(doc.stage || "—") }} → {{ doc.commits.length }}
        {{ t("筆提交", "commits") }} ·
        {{
          doc.ci.map(s.enumLabel).join(", ") ||
          t("無自動測試紀錄", "No CI records")
        }}
        → SIT
        {{ s.tr(doc.sit) }} · UAT {{ s.tr(doc.uat) }} →
        {{ doc.releases.join(", ") || t("無正式交付紀錄", "No release") }}
      </p>
      <small>{{
        t(
          "逐條確認後仍需另行簽核 UAT。",
          "Individual checks do not sign off UAT.",
        )
      }}</small>
      <p v-if="!doc.items.length">
        {{ t("請先分析需求。", "Analyze the request first.") }}
      </p>
      <details v-for="x of doc.items" :key="x.code">
        <summary>
          {{ x.code }} · {{ states[x.state][+s.en] }} · {{ x.content }}
        </summary>
        <div v-for="h of x.history" :key="h.id">
          {{ h.actor }} · v{{ h.version }} · {{ stamp(h.created_at) }} ·
          {{ states[h.state][+s.en] }} · {{ h.comment }} {{ h.evidence }}
          {{ h.reason }}
        </div>
        <form v-if="s.canEdit" class="col" @submit.prevent="mark(x)">
          <select aria-label="Acceptance result" v-model="x.state">
            <option v-for="(v, k) in states" :key="k" :value="k">
              {{ v[+s.en] }}
            </option>
          </select>
          <input
            v-model="x.comment"
            :placeholder="t('驗收意見', 'Comments')"
            maxlength="2000"
          /><input
            v-model="x.evidence"
            :placeholder="
              t('驗收證據，通過時必填', 'Evidence required to pass')
            "
            maxlength="2000"
            :required="x.state === 'passed'"
          />
          <input
            v-if="x.state === 'failed'"
            v-model="x.reason"
            :placeholder="t('退回原因', 'Reason for rejection')"
            maxlength="2000"
            required
          />
          <button :disabled="!!s.busy">
            {{ t("儲存驗收結果", "Record check") }}
          </button>
        </form>
      </details>
      <details v-if="Object.keys(doc.previous).length">
        <summary>{{ t("歷史版本紀錄", "Earlier checks") }}</summary>
        <section v-for="(list, k) of doc.previous" :key="k">
          <p v-for="h in list" :key="h.id">
            v{{ h.version }} · {{ k }} · {{ h.actor }} ·
            {{ states[h.state][+s.en] }} · {{ h.evidence }} {{ h.comment }}
            {{ h.reason }}
          </p>
        </section>
      </details>
      <RouterLink :to="'/uat?rid=' + rid"
        >{{ t("檢視正式驗收與簽核", "Open formal sign-off") }} →</RouterLink
      >
    </div>
  </details>
</template>
<style>
.acList {
  padding: 12px 16px;
  background: var(--panel);
  border: 1px solid var(--line);
  border-radius: 10px;
  margin: 10px 0;
  overflow-wrap: anywhere;
}
.acList summary {
  cursor: pointer;
  font-weight: 600;
}
.acList .col {
  margin-top: 12px;
}
.acList details {
  padding-block: 8px;
  border-top: 1px solid var(--line);
}
</style>
