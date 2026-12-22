<script setup lang="ts">
import { computed } from "vue";
import { ArrowUpRight } from "lucide-vue-next";
import { useStore, type Data } from "../store";
import {
  act,
  projectLink,
  projectRiskImpact,
  projectRiskReason,
  riskProjects,
} from "./brief";
const { projects } = defineProps<{ projects: Data[] }>();
const s = useStore(),
  { t } = s;
const risks = computed(() => riskProjects(projects));
function riskLevel(x: Data) {
  if (x.risk === "High" || x.blocked || x.late) return t("高風險", "High risk");
  if (x.risk === "Medium" || x.confirm || x.accept)
    return t("需要關注", "Needs attention");
  return t("待追蹤", "Monitor");
}
</script>
<template>
  <details v-if="risks.length" class="projectFoot">
    <summary>
      {{ t("需要關注的專案", "Projects to watch")
      }}{{
        risks.length === 3
          ? t("（優先 3 項）", " (top 3)")
          : " · " + risks.length
      }}
    </summary>
    <section
      class="deliveryHealth"
      :aria-label="t('需要關注的專案', 'Projects to watch')"
    >
      <div class="healthGrid">
        <RouterLink
          v-for="x of risks"
          :key="x.project_id || x.name"
          class="healthCard"
          :class="{ high: x.risk === 'High' || x.blocked || x.late }"
          :to="projectLink(x.name)"
        >
          <div class="healthCardMeta">
            <span class="healthLevel">{{ riskLevel(x) }}</span>
            <span>{{ x.due || t("尚未排期", "Unscheduled") }}</span>
          </div>
          <strong>{{ s.displayName(x.name) }}</strong>
          <p>
            <b>{{ t("風險原因", "Risk") }}</b>
            {{ projectRiskReason(x, s.en) }}
          </p>
          <p class="healthImpact">{{ projectRiskImpact(x, s.en) }}</p>
          <div class="healthCardFooter">
            <span>{{
              x.owners?.join(", ") || t("尚未指派負責人", "Owner not assigned")
            }}</span>
            <span>{{ act(x.action, s.en) }}<ArrowUpRight /></span>
          </div>
        </RouterLink>
      </div>
    </section>
  </details>
</template>
