<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { useRoute } from "vue-router";
import { Plus } from "lucide-vue-next";
import { useStore, type Data } from "../store";
import Modal from "../Modal.vue";

const props = defineProps<{ project: Data; staff: Data[]; today?: string }>();
const emit = defineEmits(["reload"]);
const s = useStore(),
  { t } = s,
  route = useRoute();
const rows = ref<Data[]>([]),
  draft = ref<{
    project_id: string;
    owner_id: string;
    question: string;
    options: string[];
    impact: string;
    due?: string;
  }>(),
  current = ref<Data>(),
  choice = ref<number>(),
  reason = ref(""),
  withdraw = ref(false),
  busy = ref(false),
  loading = ref(true),
  error = ref(""),
  failed = ref(false);
const owners = computed(() =>
  props.staff.filter((x) => ["PM", "Admin"].includes(x.role)),
);
const pending = computed(() =>
  rows.value
    .filter((x) => !x.closed_at)
    .sort(
      (a, b) =>
        Number(b.id === route.query.decision) -
        Number(a.id === route.query.decision),
    ),
);
const closed = computed(() => rows.value.filter((x) => x.closed_at));
const url = "/project-decisions";
async function load() {
  loading.value = true;
  failed.value = false;
  try {
    rows.value = await s.api(url + "?project_id=" + props.project.project_id);
  } catch {
    failed.value = true;
  } finally {
    loading.value = false;
  }
}
onMounted(load);
function create() {
  error.value = "";
  draft.value = {
    project_id: props.project.project_id,
    question: "",
    impact: "",
    options: ["", ""],
    due: props.today,
    owner_id: owners.value.some((x) => x.id === props.project.owner_id)
      ? props.project.owner_id
      : s.me?.id,
  };
}
function respond(d: Data, cancel: boolean) {
  error.value = "";
  reason.value = "";
  choice.value = undefined;
  withdraw.value = cancel;
  current.value = d;
}
async function send() {
  if (busy.value) return;
  const d = current.value;
  error.value = "";
  if (draft.value) {
    const options = draft.value.options.map((o: string) =>
      o.trim().toLowerCase(),
    );
    if (options.includes("") || new Set(options).size !== options.length) {
      error.value = t(
        "請填寫至少兩個不同方案。",
        "Enter at least two distinct options.",
      );
      return;
    }
  }
  busy.value = true;
  try {
    await s.api(
      d ? url + "/" + d.id + "/outcome" : url,
      "POST",
      d
        ? {
            revision: d.revision,
            action: withdraw.value ? "withdraw" : "resolve",
            choice: withdraw.value ? null : choice.value,
            reason: reason.value,
          }
        : draft.value,
    );
    current.value = undefined;
    draft.value = undefined;
    await load();
    emit("reload");
  } catch {
    error.value =
      s.error ||
      t("未能確認結果，請重新整理。", "Refresh to verify the outcome.");
  } finally {
    busy.value = false;
  }
}
</script>
<template>
  <section class="decisionDesk">
    <header class="row between wrap">
      <h3>{{ t("專案決策", "Project decisions") }}</h3>
      <button
        v-if="s.canEdit && project.status !== 'closed'"
        :disabled="!owners.length || busy || loading || failed"
        @click="create"
      >
        <Plus />{{ t("提出決策", "Request decision") }}
      </button>
    </header>
    <p v-if="loading" role="status">
      {{ t("讀取決策中…", "Loading decisions…") }}
    </p>
    <p v-else-if="failed" role="alert">
      {{ t("無法載入決策。", "Unable to load decisions.") }}
      <button @click="load">{{ t("重試", "Retry") }}</button>
    </p>
    <template v-else>
      <p v-if="!pending.length" class="muted">
        {{ t("目前沒有待決策事項。", "No decisions pending.") }}
      </p>
      <article
        v-for="d of pending"
        :key="d.id"
        class="pending"
        :class="{ selected: d.id === route.query.decision }"
      >
        <div class="row between wrap">
          <strong>{{ d.question }}</strong>
          <span :class="{ urgent: d.late }"
            >{{ d.late ? t("已逾期", "Overdue") : t("決策期限", "Decide by") }}
            {{ d.due }}</span
          >
        </div>
        <small
          >{{ t("決策人", "Decision owner") }} · {{ d.owner }}　{{
            t("提出人", "Requested by")
          }}
          · {{ d.requester }}</small
        >
        <ol>
          <li v-for="option of d.options" :key="option">{{ option }}</li>
        </ol>
        <p>{{ t("逾期影響", "Impact of delay") }} · {{ d.impact }}</p>
        <div class="row wrap">
          <button
            v-if="d.can_resolve"
            class="primary"
            @click="respond(d, false)"
          >
            {{ t("選擇方案", "Choose option") }}
          </button>
          <button v-if="d.can_withdraw" class="ghost" @click="respond(d, true)">
            {{ t("撤回", "Withdraw") }}
          </button>
        </div>
      </article>
      <details v-if="closed.length">
        <summary>
          {{ t("決策紀錄", "Decision history") }} · {{ closed.length }}
        </summary>
        <article v-for="d of closed" :key="d.id">
          <strong>{{ d.question }}</strong>
          <p>{{ d.selected || t("已撤回", "Withdrawn") }} · {{ d.reason }}</p>
          <small
            >{{ d.closed_by }} ·
            {{
              new Date(d.closed_at).toLocaleString(s.en ? "en-US" : "zh-TW")
            }}</small
          >
          <details>
            <summary>{{ t("原始提案", "Original request") }}</summary>
            <p>
              {{ d.requester }} → {{ d.owner }} ·
              {{ t("決策期限", "Decide by") }} {{ d.due }}
            </p>
            <ol>
              <li v-for="o of d.options" :key="o">{{ o }}</li>
            </ol>
            <p>{{ t("逾期影響", "Impact of delay") }} · {{ d.impact }}</p>
          </details>
        </article>
      </details>
    </template>
    <Modal
      v-if="draft || current"
      :title="
        draft
          ? t('提出決策', 'Request decision')
          : withdraw
            ? t('撤回決策', 'Withdraw request')
            : t('選擇方案', 'Choose option')
      "
      @close="
        if (!busy) {
          draft = undefined;
          current = undefined;
        }
      "
    >
      <form class="decisionForm" @submit.prevent="send">
        <strong>{{ s.displayName(project.name) }}</strong>
        <template v-if="draft">
          <label
            >{{ t("需要決定什麼？", "What needs a decision?")
            }}<input
              v-model.trim="draft.question"
              required
              maxlength="200"
              autofocus
          /></label>
          <div class="pair">
            <label
              >{{ t("決策人", "Decision owner")
              }}<select v-model="draft.owner_id" required>
                <option v-for="o of owners" :key="o.id" :value="o.id">
                  {{ o.name }} · {{ o.role }}
                </option>
              </select></label
            >
            <label
              >{{ t("決策期限", "Decide by")
              }}<input type="date" required v-model="draft.due"
            /></label>
          </div>
          <div v-for="(_, i) in draft.options" :key="i" class="decisionOption">
            <label
              >{{ t("方案", "Option") }} {{ i + 1
              }}<input v-model="draft.options[i]" maxlength="200" required
            /></label>
            <button
              v-if="i >= 2"
              type="button"
              @click="draft.options.splice(i, 1)"
            >
              {{ t("移除", "Remove") }}
            </button>
          </div>
          <button
            v-if="draft.options.length < 4"
            type="button"
            class="ghost"
            @click="draft.options.push('')"
          >
            + {{ t("加入方案", "Add option") }}
          </button>
          <label
            >{{ t("逾期影響", "Impact of delay")
            }}<textarea
              v-model.trim="draft.impact"
              required
              maxlength="200"
              rows="2"
            />
          </label>
        </template>
        <template v-if="current">
          <strong>{{ current.question }}</strong>
          <p>{{ t("逾期影響", "Impact of delay") }} · {{ current.impact }}</p>
          <fieldset v-if="!withdraw">
            <legend>{{ t("選定方案", "Select one option") }}</legend>
            <label
              class="radio"
              v-for="(option, i) of current.options"
              :key="option"
              ><input
                v-model="choice"
                type="radio"
                :value="i"
                name="chosen"
                required
              />{{ option }}</label
            >
          </fieldset>
          <label
            >{{
              withdraw
                ? t("撤回原因", "Reason for withdrawal")
                : t("決策理由", "Decision rationale")
            }}<textarea
              required
              maxlength="200"
              v-model.trim="reason"
              rows="3"
            />
          </label>
          <small>{{
            t(
              "送出後會保留紀錄。交期與驗收狀態維持原值。",
              "This records the outcome. Dates and acceptance stay unchanged.",
            )
          }}</small>
        </template>
        <p v-if="error" role="alert" class="urgent">{{ error }}</p>
        <button type="submit" class="primary" :disabled="busy">
          {{
            draft
              ? t("送出提案", "Submit request")
              : withdraw
                ? t("確認撤回", "Confirm withdrawal")
                : t("確認決策", "Record decision")
          }}
        </button>
      </form>
    </Modal>
  </section>
</template>
<style scoped>
.decisionDesk {
  margin: 14px 0;
  border: 1px solid var(--line);
  border-radius: 12px;
  padding: 16px;
  overflow-wrap: anywhere;
  min-width: 0;
}
h3 {
  margin: 0;
}
article {
  border-top: 1px solid var(--line);
  padding: 14px 0;
  margin-top: 10px;
  line-height: 1.6;
}
article.selected {
  padding-left: 12px;
  border-left: 3px solid var(--purple);
}
ol {
  list-style: decimal;
  padding-left: 22px;
  margin: 10px 0;
}
.urgent {
  color: var(--danger);
}
small {
  display: block;
  margin-top: 5px;
  color: var(--muted);
}
summary {
  color: var(--purple);
  font-weight: 600;
}
details {
  margin-top: 14px;
}
.decisionForm,
.decisionForm label {
  display: grid;
  gap: 6px;
  min-width: 0;
}
.decisionForm {
  gap: 14px;
  margin-top: 16px;
}
.decisionOption,
.pair {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  gap: 10px;
  align-items: end;
}
.decisionOption label:only-child {
  grid-column: 1 / -1;
}
.decisionForm input:not([type="radio"]),
.decisionForm select,
.decisionForm textarea {
  width: 100%;
  min-width: 0;
}
.decisionForm .radio {
  display: flex;
  flex-direction: row;
  justify-content: flex-start;
  text-align: left;
  gap: 10px;
  margin: 10px 0;
  align-items: center;
}
.radio input {
  width: 16px;
  height: 16px;
  flex: none;
}
fieldset {
  border: 1px solid var(--line);
  border-radius: 8px;
  min-width: 0;
}
@media (max-width: 560px) {
  .decisionForm {
    gap: 10px;
  }
  .pair {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
