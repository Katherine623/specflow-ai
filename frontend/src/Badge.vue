<script setup lang="ts">
import { useStore, statuses, priorities } from "./store";
import { SignalLow, SignalMedium, SignalHigh, Minus } from "lucide-vue-next";
defineProps<{ value: string }>();
const s = useStore();
</script>
<template>
  <span
    v-if="statuses.includes(value)"
    :class="['badge', 's' + statuses.indexOf(value)]"
    ><i />{{ s.tr(value) }}</span
  >
  <span v-else class="priority"
    ><component
      :is="
        [SignalHigh, SignalMedium, SignalLow, Minus, Minus][
          priorities.indexOf(value)
        ]
      "
      :class="'p' + priorities.indexOf(value)"
    />{{ s.tr(value) }}</span
  >
</template>
