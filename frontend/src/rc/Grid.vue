<script setup lang="ts">
import { ref, computed, watch, onMounted, onBeforeUnmount } from "vue";
import {
  ArrowUpDown,
  ChevronLeft,
  ChevronRight,
  Search,
} from "lucide-vue-next";
import { hasInternalTerm, useStore, type Data } from "../store";
import { stamp } from "../delivery";
import { asc, asText } from "./shared";
const props = defineProps<{
  rows: Data[];
  cols: Record<string, string>;
  size?: number;
  hint?: string;
  localDate?: string;
}>();
const s = useStore(),
  { t } = s,
  q = ref(""),
  key = ref(""),
  descending = ref(false),
  page = ref(1);
const scrollBox = ref<HTMLDivElement>();
const canScroll = ref(false);
let observer: ResizeObserver | undefined;
function measure() {
  const el = scrollBox.value;
  canScroll.value = !!el && el.scrollWidth > el.clientWidth + 2;
}
onMounted(() => {
  if (!scrollBox.value || typeof ResizeObserver === "undefined") return;
  observer = new ResizeObserver(measure);
  observer.observe(scrollBox.value);
  const table = scrollBox.value.querySelector("table");
  if (table) observer.observe(table);
});
onBeforeUnmount(() => observer?.disconnect());
// 內部模式與舊版資料名稱一律轉成顯示用文字。
function cell(row: Data, k: string) {
  const text = asText(row[k]);
  if (props.localDate === k) return stamp(row[k]);
  if (k === "provider") return s.providerLabel(text) || text;
  if (k === "mode") return s.modeLabel(text) || text;
  if (["jira", "jira_key", "issue_key"].includes(k))
    return s.issueLabel(text, row.jira_mode);
  const shown = s.displayName(text);
  return hasInternalTerm(shown) ? s.tr(shown) : shown;
}
const filtered = computed(() => {
  let a = props.rows.filter((x) =>
    Object.keys(props.cols).some((k) =>
      [asText(x[k]), cell(x, k)].some((v) =>
        v.toLowerCase().includes(q.value.trim().toLowerCase()),
      ),
    ),
  );
  if (key.value)
    a.sort(
      (x, y) => asc(x[key.value], y[key.value]) * (descending.value ? -1 : 1),
    );
  return a;
});
const limit = computed(() => props.size || 10),
  pages = computed(() => Math.ceil(filtered.value.length / limit.value) || 1);
watch([q, key, () => props.rows], () => {
  page.value = 1;
});
function sort(k: string) {
  descending.value = k === key.value && !descending.value;
  key.value = k;
}
</script>
<template>
  <section class="panel rcGrid">
    <header class="row wrap between">
      <label class="navSearch"
        ><Search /><input
          type="search"
          v-model="q"
          :placeholder="t('搜尋表格', 'Search table')"
          :aria-label="t('搜尋表格', 'Search table')" /></label
      ><slot name="bar" /><small
        >{{ filtered.length }} {{ t("筆", "records") }}</small
      >
    </header>
    <small v-if="canScroll && filtered.length" class="noPrint scrollHint"
      >{{
        t("左右滑動查看其餘欄位", "Scroll sideways for more columns")
      }}
      ↔</small
    >
    <div
      ref="scrollBox"
      class="rcScroll"
      tabindex="0"
      :aria-label="t('資料表', 'Data table')"
    >
      <table>
        <thead>
          <tr>
            <th
              v-for="(name, k) in cols"
              :key="k"
              :aria-sort="
                key === k ? (descending ? 'descending' : 'ascending') : 'none'
              "
            >
              <button @click="sort(String(k))">
                {{ name }}<ArrowUpDown />
              </button>
            </th>
            <th v-if="$slots.default">{{ t("操作", "Actions") }}</th>
          </tr>
        </thead>
        <tbody>
          <tr
            v-for="(row, i) in filtered.slice((page - 1) * limit, page * limit)"
            :key="i"
          >
            <td v-for="(_, k) in cols" :key="k">
              <slot :name="'cell-' + k" :row="row"
                ><span
                  :title="
                    localDate === k && row[k]
                      ? row[k] + ' UTC'
                      : cell(row, String(k))
                  "
                  >{{ cell(row, String(k)) }}</span
                ></slot
              >
            </td>
            <td v-if="$slots.default">
              <div class="row"><slot :row="row" /></div>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
    <p v-if="!filtered.length" class="empty">
      {{ hint || t("尚無符合資料", "No matching records") }}
    </p>
    <footer v-if="pages > 1" class="row">
      <button aria-label="Previous page" :disabled="page <= 1" @click="page--">
        <ChevronLeft /></button
      >{{ page }} / {{ pages
      }}<button
        aria-label="Next page"
        :disabled="page >= pages"
        @click="page++"
      >
        <ChevronRight />
      </button>
    </footer>
  </section>
</template>
