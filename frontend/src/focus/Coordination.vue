<script setup lang="ts">
import { computed } from "vue";
import {
  GitPullRequestArrow,
  UsersRound,
  ChevronRight,
  RefreshCw,
} from "lucide-vue-next";
import { useStore, type Data } from "../store";
const { data } = defineProps<{ data: Data }>();
const s = useStore(),
  { t } = s;
const decisions = computed<Data[]>(() => data.decisions ?? []);
const lateCount = computed(() => decisions.value.filter((d) => d.late).length);
const overlaps = computed<Data[]>(() => data.overlaps ?? []);
const checks = computed(() =>
  ((data.items ?? []) as Data[]).flatMap((item) =>
    ((item.source_checks || []) as string[]).map((code) => ({
      item,
      code,
      github: code.startsWith("github"),
      failed: code.endsWith("error"),
    })),
  ),
);
const governance = (row: Data) => ({
  path: "/projects",
  query: { project: row.project, view: "governance", decision: row.id },
});
</script>
<template>
  <section
    v-if="decisions.length || overlaps.length || checks.length"
    class="coord panel"
    :aria-label="t('需要協調', 'Needs coordination')"
  >
    <details v-if="decisions.length" class="requests">
      <summary>
        <GitPullRequestArrow /><strong
          >{{ t("待決策", "Decisions needed") }} · {{ decisions.length
          }}<b v-if="lateCount" class="urgent">
            · {{ t("已逾期", "Overdue") }} {{ lateCount }}</b
          ></strong
        >
        <span>{{ decisions[0].owner }} · {{ decisions[0].question }}</span
        ><ChevronRight class="angle" />
      </summary>
      <RouterLink
        v-for="d of decisions"
        :key="d.id"
        :to="governance(d)"
        class="entry"
      >
        <span
          ><b>{{ d.question }}</b
          ><small
            >{{ s.displayName(d.project) }} · {{ d.owner
            }}{{ d.mine ? t("（我）", " (me)") : "" }}</small
          ></span
        >
        <span :class="{ urgent: d.late }"
          >{{ d.late ? t("已逾期", "Overdue") : t("決策期限", "Decide by") }}
          {{ d.due }}</span
        ><ChevronRight />
      </RouterLink>
    </details>
    <details v-if="overlaps.length" class="overlaps">
      <summary>
        <UsersRound /><strong
          >{{ t("跨案交期重疊", "Cross-project deadlines") }} ·
          {{ overlaps.length }}</strong
        >
        <span
          >{{ overlaps[0].owner }} · {{ overlaps[0].start }} –
          {{ overlaps[0].end }}</span
        ><ChevronRight class="angle" />
      </summary>
      <p>
        {{
          t(
            "本週和下週，同一人有多個專案在同一週到期。請確認優先順序，實際負荷仍需核對工時。",
            "This week and next, check priorities for people with deadlines across projects. Hours and availability are not included.",
          )
        }}
      </p>
      <div v-for="g of overlaps" :key="g.owner_id + g.start" class="group">
        <b>{{ g.owner }}{{ g.mine ? t("（我）", " (me)") : "" }}</b> ·
        {{ g.start }} – {{ g.end }}
        <div v-for="task of g.tasks" :key="task.id" class="entry">
          <span
            ><RouterLink :to="{ path: '/tasks', query: { task: task.id } }">{{
              task.title
            }}</RouterLink>
            <small
              ><RouterLink
                :to="{
                  path: '/projects',
                  query: { project: task.project, view: 'governance' },
                }"
                >{{ s.displayName(task.project) }} ·
                {{ t("風險與決策", "Risks & decisions") }} →</RouterLink
              ></small
            ></span
          >
          <span :class="{ urgent: task.target < data.today }"
            >{{ task.forecast ? t("預估", "Forecast") : t("到期", "Due") }}
            {{ task.target
            }}<small
              v-if="task.forecast && task.due && task.due !== task.target"
              >{{ t("原訂", "Original") }} {{ task.due }}</small
            ></span
          >
        </div>
      </div>
    </details>
    <details v-if="checks.length" class="sourceChecks">
      <summary>
        <RefreshCw /><strong
          >{{ t("回報前核對來源", "Verify before reporting") }} ·
          {{ checks.length }}</strong
        >
        <span>{{
          t(
            "同步異常或超過 24 小時未更新",
            "Sync failed or no refresh in 24 hours",
          )
        }}</span><ChevronRight class="angle" />
      </summary>
      <RouterLink
        v-for="c in checks"
        :key="c.item.id + c.code"
        class="entry"
        :to="
          c.github
            ? '/github?rid=' + c.item.id
            : '/requirements/' + c.item.id + '?tab=delivery'
        "
      >
        <span
          ><b>{{ s.displayName(c.item.title) }}</b
          ><small
            >{{ s.displayName(c.item.project) }} ·
            {{ c.github ? "GitHub" : "Jira" }}
            {{
              (c.github ? c.item.github_sample : c.item.jira_sample) ||
              c.item.demo
                ? t("（模擬）", " (simulated)")
                : ""
            }}</small
          ></span
        >
        <span :class="{ urgent: c.failed }">{{
          c.failed
            ? t("同步異常", "Sync failed")
            : t("資料待更新", "Refresh needed")
        }}</span><ChevronRight />
      </RouterLink>
    </details>
  </section>
</template>
<style scoped>
.coord.panel {
  padding: 0 18px;
  margin: 0 0 16px;
  overflow-wrap: anywhere;
}
details + details,
.entry {
  border-top: 1px solid var(--line);
}
summary,
.entry {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 13px 0;
  min-width: 0;
}
summary {
  list-style: none;
  color: var(--navy);
}
summary::-webkit-details-marker {
  display: none;
}
summary::before {
  display: none;
}
summary span,
.entry span:first-child {
  flex: 1;
  min-width: 0;
}
summary span {
  overflow: hidden;
  white-space: nowrap;
  text-overflow: ellipsis;
  color: var(--muted);
}
details[open] summary span {
  visibility: hidden;
}
svg {
  width: 17px;
  height: 17px;
  flex: none;
}
details[open] .angle {
  transform: rotate(90deg);
}
.group {
  padding: 10px 0;
}
.group > b {
  display: inline-block;
  margin-bottom: 10px;
}
small,
p {
  display: block;
  margin: 4px 0;
  color: var(--muted);
}
a:hover {
  text-decoration: underline;
}
.urgent {
  color: var(--danger);
  font-weight: 600;
}
@media (max-width: 640px) {
  .entry {
    flex-wrap: wrap;
    gap: 5px;
  }
  .entry span:first-child {
    flex-basis: 100%;
  }
  .entry svg {
    margin-left: auto;
  }
  summary span {
    display: none;
  }
  summary .angle {
    margin-left: auto;
  }
}
</style>
