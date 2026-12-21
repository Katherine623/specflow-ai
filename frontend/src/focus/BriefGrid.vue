<script setup lang="ts">
import { computed } from "vue";
import { ArrowUpDown } from "lucide-vue-next";
import { useStore, numberId, type Data } from "../store";
import { act } from "./brief";
const props = defineProps<{ items: Data[]; followUps: Map<string, Data> }>();
defineEmits<{ order: [col: string] }>();
const s = useStore(),
  { t } = s;
const fields = computed(() => [
  ["number", t("需求編號", "ID")],
  ["title", t("需求名稱", "Request")],
  ["customer", t("客戶", "Customer")],
  ["owner", t("負責人", "Owner")],
  ["priority", t("優先順序", "Priority")],
  ["status", t("目前階段", "Stage")],
  ["delivery", t("截止日期", "Due date")],
  ["", t("下一步", "Next step")],
]);
function next(x: Data) {
  const item = props.followUps.get(x.id);
  if (item && item.action !== "scope" && item.status === x.status)
    return { label: act(item.action, s.en), url: item.url };
  return {
    label:
      x.status === "Draft"
        ? t("分析需求", "Analyze")
        : t("檢視需求", "Check scope"),
    url: "/requirements/" + x.id,
  };
}
const rows = computed<Data[]>(() =>
  props.items.map((row) => ({ ...row, next: next(row) })),
);
</script>
<template>
  <div class="briefGrid">
    <div class="briefHead">
      <template v-for="[k, n] in fields" :key="k"
        ><button v-if="k" @click="$emit('order', k)">
          {{ n }}<ArrowUpDown /></button
        ><span v-else>{{ n }}</span></template
      >
    </div>
    <div class="briefRow" v-for="row in rows" :key="row.id">
      <div v-for="([k, n], i) in fields" :key="k" :data-label="n">
        <small v-if="!i">{{ numberId(row.number) }}</small><RouterLink
          v-else-if="k === 'title'"
          :to="'/requirements/' + row.id"
          class="reqLink"
          ><strong>{{ s.displayName(row.title) }}</strong></RouterLink
        >
        <span v-else-if="k === 'status'"
          >{{ s.tr(row.status)
          }}<small v-if="row.jira_status"> · {{ row.jira_status }}</small></span
        >
        <span v-else-if="k === 'delivery'">{{
          row.delivery || row.due_date || "—"
        }}</span>
        <span v-else-if="k === 'priority'">{{ s.tr(row.priority) }}</span>
        <span v-else-if="k">{{
          k === "customer" ? s.displayName(row[k]) : row[k]
        }}</span><RouterLink v-else class="nextLink" :to="row.next.url"
          ><b>{{ row.next.label }} ›</b></RouterLink
        >
      </div>
    </div>
  </div>
</template>
<style scoped>
.briefRow {
  position: relative;
}
.reqLink {
  color: inherit;
}
.reqLink::after {
  content: "";
  position: absolute;
  inset: 0;
}
.nextLink {
  position: relative;
  z-index: 1;
  display: inline-block;
}
.nextLink:hover {
  text-decoration: underline;
}
.briefRow,
.briefHead {
  display: grid;
  grid-template-columns: 0.98fr 2fr 1.2fr 1fr 1fr 1.16fr 1.16fr 1fr;
  gap: 12px;
  align-items: center;
  border-top: 1px solid var(--line);
  padding: 18px;
  font-size: 13px;
  line-height: 1.55;
  overflow-wrap: anywhere;
  color: var(--ink);
}
.briefRow:hover,
.briefHead {
  background: var(--soft);
}
.briefHead button {
  background: transparent;
  padding: 0;
  justify-content: flex-start;
  border: 0;
  font-size: 12px;
  color: inherit;
  white-space: normal;
}
.briefHead svg {
  width: 12px;
}
.briefGrid b,
.briefRow:hover strong {
  color: var(--purple);
}
.briefGrid small {
  color: var(--muted);
  font-size: 12px;
}
@media (max-width: 1160px) {
  .briefRow {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .briefRow div:before {
    content: attr(data-label);
    display: block;
    font-size: 12px;
    color: var(--muted);
  }
  .briefHead {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    padding-block: 6px;
  }
  .briefHead span {
    display: none;
  }
}
</style>
