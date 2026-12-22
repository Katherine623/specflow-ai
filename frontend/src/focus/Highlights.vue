<script setup lang="ts">
import BedrockAdvice from "../focus/BedrockAdvice.vue";
import { computed } from "vue";
import { Sparkles, ArrowUpRight } from "lucide-vue-next";
import { useStore, type Data } from "../store";
import { act, reason, focusItems } from "./brief";
const props = defineProps<{
    items: Data[];
    decisions?: Data[];
    today?: string;
    limit: number;
    rid?: string;
    project?: string;
  }>(),
  s = useStore(),
  { t } = s;
const picks = computed(() => {
  const tasks = focusItems(props.items);
  const decisions = props.rid
    ? []
    : (props.decisions || [])
        .filter((d) => !props.project || d.project === props.project)
        .filter(
          (d, i) => d.due <= (props.today || "") || (!tasks.length && i === 0),
        )
        .map((d) => ({
          ...d,
          action: "decision",
          title: d.question,
          url: {
            path: "/projects",
            query: { project: d.project, view: "governance", decision: d.id },
          },
        }));
  return [...decisions, ...tasks].slice(0, props.limit) as Data[];
});
</script>
<template>
  <section class="panel insights">
    <header>
      <h2><Sparkles />{{ t("AI 今日重點", "AI daily brief") }}</h2>
      <small>{{ t("本機規則", "Local rules") }}</small>
    </header>
    <div v-if="!picks.length" class="quiet">
      {{
        t("目前沒有需要優先處理的項目。", "Nothing needs immediate attention.")
      }}
    </div>
    <RouterLink v-for="(x, i) of picks" :key="x.id" :to="x.url">
      <span class="insightOrder">{{ i + 1 }}</span>
      <div>
        <strong>{{ act(x.action, s.en) }} · {{ x.project || x.owner }}</strong>
        <p>{{ x.next_task || x.title }}</p>
        <small
          >{{ reason(x, s.en) }} · {{ x.owner
          }}{{ x.due ? " · " + x.due : "" }}</small
        >
      </div>
      <ArrowUpRight
    /></RouterLink>
    <BedrockAdvice
      v-if="picks.length"
      :request="{ kind: 'focus', rid: rid || null, project: project || null }"
      :label="t('請 Bedrock 排定今日優先順序', 'Prioritize with Bedrock')"
    />
  </section>
</template>

<style scoped>
.insights .modelAdvice {
  padding: 0 14px 14px;
}
.insights > a {
  gap: 10px;
  align-items: center;
}
.insights > a + a {
  border-top: 1px solid var(--line);
  padding-top: 12px;
}
.insights > a > svg {
  flex-shrink: 0;
}
</style>
