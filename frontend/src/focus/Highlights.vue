<script setup lang="ts">
import { computed } from "vue";
import { Sparkles, ArrowUpRight } from "lucide-vue-next";
import { useStore, type Data } from "../store";
import { act, reason, focusItems } from "./brief";
const props = defineProps<{ items: Data[]; limit: number }>(),
  s = useStore(),
  { t } = s;
const picks = computed(() => focusItems(props.items).slice(0, props.limit));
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
        <p>{{ x.title }}</p>
        <small
          >{{ reason(x, s.en) }} · {{ x.owner
          }}{{ x.due ? " · " + x.due : "" }}</small
        >
      </div>
      <ArrowUpRight
    /></RouterLink>
  </section>
</template>
