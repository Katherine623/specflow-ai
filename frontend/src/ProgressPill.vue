<script setup lang="ts">
import { useStore } from "./store";
import { term } from "./delivery";
defineProps<{
  kind: "risk" | "sync" | "stage";
  value: string;
  text?: string | null;
}>();
const s = useStore();
</script>
<template>
  <span v-if="value" :class="['progressPill', kind, value]"
    ><i />{{ kind === "stage" ? s.enumLabel(text) : term(value, s.en) }}</span
  ><span v-else class="muted">—</span>
</template>
