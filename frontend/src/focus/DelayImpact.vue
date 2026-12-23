<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { useStore, type Data } from "../store";
import { Clock3, ChevronDown } from "lucide-vue-next";
const dayCount = (value: number) => value + (value === 1 ? " day" : " days");
const props = defineProps<{ data: Data; projectId: string; tasks: Data[] }>();
defineEmits<{ forecast: [task: Data] }>();
const s = useStore(),
  { t } = s;
const expanded = ref(false),
  priority = ref<Data>(),
  error = ref("");
const rows = computed<Data[]>(() => props.data.tasks);
const main = computed<Data | undefined>(
  () =>
    rows.value.find((x) => props.data.roots.includes(x.id)) || rows.value[0],
);
const advice = computed<string[][]>(
  () => priority.value?.actions || props.data.actions,
);
const missing = computed(() =>
  props.tasks.filter(
    (x) =>
      props.data.missing.includes(x.id) &&
      !rows.value.some((y) => y.id === x.id),
  ),
);
const task = (id: string) => props.tasks.find((x) => x.id === id);
watch(
  () => props.data,
  () => {
    priority.value = undefined;
    error.value = "";
  },
);
watch(
  () => props.projectId,
  () => {
    expanded.value = false;
  },
);
async function prioritize() {
  const current = props.data;
  try {
    const result = await s.api("/copilot/delay", "POST", {
      project_id: props.projectId,
      use_model: true,
    });
    if (current === props.data) priority.value = result;
  } catch {
    error.value = t(
      "模型暫時無法使用，保留規則建議。",
      "Model unavailable. Showing rule-based guidance.",
    );
  }
}
</script>
<template>
  <section
    class="delayImpact"
    :class="{ buffered: data.days === 0 }"
    aria-live="polite"
  >
    <header>
      <Clock3 :size="18" />
      <h3>
        {{ t("交付風險", "Delivery risk") }} ·
        {{
          data.days == null
            ? t("待確認交期", "Date unconfirmed")
            : data.days === 0
              ? t("緩衝足夠，交期不變", "Within buffer, delivery unchanged")
              : t(
                  "可能延遲 " + data.days + " 天",
                  "May slip by " + dayCount(data.days),
                )
        }}
      </h3>
    </header>
    <p v-if="main">
      <strong>{{ main.title }}</strong> · {{ main.owner }}
      <span v-if="main.overdue">
        ·
        {{
          t(
            "工作已逾期 " + main.overdue + " 天",
            "Task overdue by " + dayCount(main.overdue),
          )
        }}</span
      >
      <span v-if="main.blocked"> · {{ t("受阻", "Blocked") }}</span>
    </p>
    <p v-if="main?.reason">{{ main.reason }}</p>
    <p v-if="data.milestones.length">
      {{ t("逾期里程碑", "Overdue milestones") }} ·
      {{ data.milestones.join("、") }}
    </p>
    <p v-if="data.cycle">
      {{
        t("前置工作形成循環，請核對相依性。", "Review the dependency cycle.")
      }}
    </p>
    <p v-if="data.late_plan && !main">
      {{
        t(
          "原訂交付日已過，請核對尚未完成的工作。",
          "The project deadline passed. Review open work.",
        )
      }}
    </p>
    <div class="dates">
      <span
        >{{ t("原定交付", "Committed") }}
        <strong>{{ data.due || "—" }}</strong></span
      >
      <span
        >{{ t("預估交付", "Forecast") }}
        <strong>{{ data.estimated || t("待確認", "Unknown") }}</strong></span
      >
    </div>
    <p v-if="advice.length">
      <small>{{
        priority?.source === "OpenAI"
          ? t("OpenAI 排序", "Prioritized by OpenAI")
          : t("規則建議", "Rule-based")
      }}</small>
      {{ advice[0][+s.en] }}
    </p>
    <div class="row wrap">
      <button :aria-expanded="expanded" @click="expanded = !expanded">
        {{
          expanded
            ? t("收合詳細資訊", "Hide details")
            : rows.length
              ? t("查看受影響工作", "View affected tasks")
              : t("查看詳細資訊", "View details")
        }}
        <ChevronDown :size="14" />
      </button>
      <button
        v-if="s.canEdit && main && task(main.id)"
        @click="$emit('forecast', task(main.id)!)"
      >
        {{ t("更新預計完成日", "Update forecast") }}
      </button>
    </div>
    <div class="detail" v-if="expanded">
      <p v-if="data.days == null" class="muted">
        {{
          t(
            "資料不足，尚無法估算。請核對交期、里程碑及剩餘工期。",
            "Check the deadline, milestones and remaining time before estimating.",
          )
        }}
      </p>
      <div v-for="x in rows" :key="x.id" class="step">
        <div>
          <small v-if="x.requires.length"
            >{{ t("等待", "After") }}
            {{
              x.requires
                .map((id: string) => task(id)?.title)
                .filter(Boolean)
                .join("、")
            }}
            →</small
          >
          <RouterLink :to="'/tasks?task=' + x.id"
            >{{ x.title }} · {{ x.owner }} ↗</RouterLink
          >
          <span
            >{{ x.due || "—" }} → {{ x.finish || t("待確認", "Unknown") }}
            <template v-if="x.overdue">
              ·
              {{
                t(
                  "工作逾期 " + x.overdue + " 天",
                  "Overdue by " + dayCount(x.overdue),
                )
              }}</template
            >
            <template v-if="x.blocked">
              · {{ x.reason || t("受阻", "Blocked") }}</template
            >
          </span>
        </div>
        <button
          v-if="s.canEdit && task(x.id)"
          @click="$emit('forecast', task(x.id)!)"
        >
          {{ t("調整預估", "Edit estimate") }}
        </button>
      </div>
      <div v-for="x in missing" :key="x.id" class="step">
        <span>{{ x.title }} · {{ t("缺少排程", "Missing schedule") }}</span>
        <button v-if="s.canEdit" @click="$emit('forecast', x)">
          {{ t("補齊預估", "Add estimate") }}
        </button>
      </div>
      <p v-for="entry in advice.slice(1)" :key="entry[0]">{{ entry[+s.en] }}</p>
      <button
        v-if="
          s.me?.copilot_model && s.canEdit && advice.length > 1 && !priority
        "
        :disabled="!!s.busy"
        @click="prioritize"
      >
        {{
          t(
            "同意傳送風險類別，由 OpenAI 排序建議",
            "Share risk categories with OpenAI to prioritize advice",
          )
        }}
      </button>
      <p v-if="error" class="warn">{{ error }}</p>
    </div>
  </section>
</template>
<style scoped>
.delayImpact {
  --accent: var(--schedule-warning);
  margin: 16px 0;
  padding: 16px 18px;
  border: 1px solid var(--line);
  border-left: 3px solid var(--accent);
  border-radius: 10px;
  background: color-mix(in srgb, var(--accent) 5%, var(--paper));
  color: var(--ink);
  overflow-wrap: anywhere;
}
.buffered {
  --accent: var(--positive);
}
header,
.dates,
.step {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}
header {
  color: var(--accent);
}
header h3 {
  margin: 0;
  font-size: 16px;
  color: inherit;
}
strong,
.step a {
  color: var(--fig);
}
.dates {
  gap: 6px 24px;
  font-variant-numeric: tabular-nums;
}
small {
  color: var(--muted);
  margin-right: 6px;
}
p {
  margin: 10px 0;
  line-height: 1.6;
}
.detail {
  margin-top: 12px;
}
.step {
  justify-content: space-between;
  padding: 10px 0;
  border-top: 1px solid var(--line);
}
.step div {
  display: grid;
  gap: 3px;
  min-width: 0;
}
@media (max-width: 550px) {
  .delayImpact {
    padding: 12px;
  }
  .dates {
    display: grid;
  }
}
</style>
