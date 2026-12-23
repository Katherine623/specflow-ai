<script setup lang="ts">
import BedrockAdvice from "../focus/BedrockAdvice.vue";
import { computed, reactive, ref } from "vue";
import { useStore, type Data, numberId } from "../store";
import { useRc, label } from "./shared";
import { stamp } from "../delivery";
import Grid from "./Grid.vue";
import CopilotTools from "../focus/CopilotTools.vue";
import { Sparkles, ArrowUpRight } from "lucide-vue-next";
const { items, data: d, page, rid, r, run } = useRc(),
  s = useStore(),
  { t } = s;
const q = ref(""),
  messages = ref<Data[]>([]),
  tools = [
    "get_project_status",
    "get_requirement_details",
    "get_jira_progress",
    "get_github_activity",
    "get_test_coverage",
    "get_open_risks",
    "get_overdue_tasks",
    "get_change_impact",
    "get_uat_status",
    "search_knowledge_base",
    "generate_weekly_report",
  ],
  consent = ref(false),
  tool = ref("");
const suggestions = [
  ["今天最該處理哪些風險？", "What risks need attention today?"],
  ["哪些 Jira 完成但還沒驗收？", "Which Jira issues still need UAT?"],
  ["哪些需求沒有測試？", "Which requests lack tests?"],
  ["本週專案進度", "Weekly project status"],
  ["這次修改影響哪些 API？", "Which APIs are affected?"],
  ["哪些跨部門依賴未解除？", "What dependencies remain?"],
];
async function ask() {
  if (!q.value.trim()) return;
  const question = q.value;
  const use_model = consent.value && !tool.value && s.canEdit;
  consent.value = false;
  try {
    const a = await s.api("/copilot", "POST", {
      question,
      use_model,
      en: s.en,
      rid: rid.value || null,
      tool: tool.value || null,
    });
    messages.value.unshift({ ...a, question });
    q.value = "";
  } catch {
    return;
  }
}
const ratings = ref<Data>({ ...d.value.limits }),
  editing = ref("");
function initial() {
  return {
    title: "",
    category: "Risk",
    owner: s.me?.name || "",
    status: "Open",
    mitigation: "",
    evidence: "",
    probability: 3,
    impact: 3,
    due: null,
    dependency_id: null,
  };
}
const draft = reactive<Data>(initial());
function edit(row: Data) {
  rid.value = row.requirement_id;
  editing.value = row.id;
  for (const k in draft) draft[k] = row[k];
}
async function save() {
  const a = await run(
    "/risks" + (editing.value ? "?item=" + editing.value : ""),
    { ...draft, due: draft.due || null, requirement_id: rid.value },
  );
  if (a) {
    editing.value = "";
    Object.assign(draft, initial());
  }
}
const risks = computed<Data[]>(() =>
  d.value.items
    .filter(
      (x: Data) =>
        (!rid.value || x.requirement_id === rid.value) &&
        (page !== "tasks" ||
          x.owner === s.me?.name ||
          items.value.some((i) => i.id === x.requirement_id && i.mine)),
    )
    .map((x: Data) => ({
      ...x,
      request: numberId(x.number),
      name: label(x.title, s.en),
    })),
);
const cols = computed(() => ({
  request: t("需求", "Request"),
  name: t("原因", "Reason"),
  owner: t("負責人", "Owner"),
  due: t("到期", "Due"),
  score: t("分數", "Score"),
  severity: t("等級", "Severity"),
  mitigation: t("對策", "Mitigation"),
  evidence: t("證據", "Evidence"),
  updated_at: t("更新時間（本機）", "Updated (local)"),
}));
const detail = ref<Data>();
</script>
<template>
  <template v-if="page === 'copilot'">
    <CopilotTools :rid="rid" :project="r?.project" />
    <section class="panel col">
      <h2 class="row">
        <Sparkles />{{
          t("從專案資料取得有依據的答案", "Answers grounded in project data")
        }}
      </h2>
      <div class="row">
        <button
          v-for="[cn, en] in suggestions"
          :key="cn"
          @click="
            q = t(cn, en);
            tool = '';
            ask();
          "
        >
          {{ t(cn, en) }}
        </button>
      </div>
      <form class="col" @submit.prevent="ask">
        <textarea
          v-model="q"
          required
          maxlength="700"
          aria-label="Question"
          :placeholder="
            t(
              '輸入問題，可指定 REQ 編號',
              'Ask a question or include a REQ number',
            )
          "
        />
        <label v-if="s.me?.copilot_model && s.canEdit && !tool"
          ><input type="checkbox" v-model="consent" />{{
            t(
              "僅本次允許將白名單關鍵詞交由 OpenAI 選擇工具，可能計費",
              "Allow OpenAI to route approved keywords once. Fees may apply.",
            )
          }}</label
        >
        <div class="row between">
          <details>
            <summary>{{ t("進階工具", "Advanced tools") }}</summary>
            <select v-model="tool" aria-label="Tool">
              <option value="">
                {{ t("自動選取唯讀工具", "Auto-select read tool") }}
              </option>
              <option v-for="x in tools" :key="x">{{ x }}</option>
            </select>
          </details>
          <button class="primary" :disabled="!!s.busy">
            {{
              s.me?.owner_bedrock
                ? t("只查工作區資料", "Search workspace only")
                : t("送出問題", "Ask")
            }}
            <ArrowUpRight />
          </button>
        </div>
      </form>
      <BedrockAdvice
        v-if="!tool"
        :request="{ kind: 'assistant', rid: rid || null, question: q.trim() }"
        :disabled="!q.trim()"
        :label="t('詢問 Bedrock', 'Ask Bedrock')"
      />
      <small v-if="!s.me?.owner_bedrock">{{
        t(
          "本機規則工具 · 不把文件或程式碼傳給外部模型",
          "Local tool routing · No documents or source sent to an external model",
        )
      }}</small>
    </section>
    <section class="panel col" v-for="(msg, i) in messages" :key="i">
      <h2>{{ msg.question }}</h2>
      <p class="answer">{{ msg.conclusion }}</p>
      <p>{{ t("建議行動", "Action") }} · {{ msg.action }}</p>
      <div class="listRow" v-for="(x, j) in msg.sources" :key="j">
        <a :href="x.url" target="_blank" rel="noopener">{{ x.label }} ↗</a
        ><span class="stretch">{{ x.detail }}</span
        ><small>{{ stamp(x.at) }}</small>
      </div>
      <p v-if="msg.missing" class="sub">
        {{ t("待確認", "Unknown") }} · {{ msg.missing }}
      </p>
      <small>{{ t("資料更新", "Updated") }} · {{ stamp(msg.updated) }}</small>
      <details>
        <summary>{{ t("查詢方式", "Query details") }}</summary>
        <code>{{ msg.tool }}</code>
      </details>
    </section></template
  >
  <template v-else>
    <template v-if="page === 'tasks'"
      ><h2>{{ t("我負責的需求", "My requests") }}</h2>
      <Grid
        :rows="items.filter((x) => x.mine)"
        :cols="{
          number: 'REQ',
          title: t('標題', 'Title'),
          project: t('專案', 'Project'),
          status: t('狀態', 'Status'),
        }"
        ><template #default="{ row }"
          ><RouterLink :to="'/requirements/' + row.id">{{
            t("檢視", "Open")
          }}</RouterLink></template
        ></Grid
      ></template
    >
    <div class="metrics">
      <div v-for="v in ['High', 'Medium', 'Low']" :key="v">
        {{ label(v, s.en) }} · {{ t("風險", "Risk")
        }}<b>{{ risks.filter((x) => x.severity === v).length }}</b>
      </div>
    </div>
    <p class="answer">
      {{
        t(
          "規則分數為可能性等級 × 影響等級，並非延期機率。",
          "Score = likelihood rating × impact rating. This is not a delay probability.",
        )
      }}<br />{{
        [...new Set(risks.map((x) => x.mitigation?.trim()).filter(Boolean))]
          .slice(0, 3)
          .join(" · ")
      }}
    </p>
    <BedrockAdvice
      :request="{ kind: 'risk', rid: rid || null }"
      :label="t('用 Bedrock 分析風險', 'Assess risks with Bedrock')"
    />
    <Grid :rows="risks" :cols="cols" local-date="updated_at"
      ><template #cell-score="{ row }"
        ><span class="tag" :class="row.severity === 'High' ? 'bad' : 'med'"
          >{{ row.probability }} × {{ row.impact }} = {{ row.score }}</span
        ></template
      ><template #default="{ row }"
        ><button @click="detail = row">{{ t("依據", "Evidence") }}</button
        ><RouterLink :to="'/requirements/' + row.requirement_id"
          >↗</RouterLink
        ></template
      ></Grid
    >
    <p class="soft" v-if="detail">
      {{ detail.id }} · {{ detail.name }} · {{ detail.evidence }} ·
      {{ detail.mitigation }}
    </p>
    <template v-if="page === 'risks'">
      <h2>
        {{
          t(
            "風險、假設、問題與相依事項",
            "Risks, assumptions, issues and dependencies",
          )
        }}
      </h2>
      <Grid
        :rows="d.raid.filter((x: Data) => !rid || x.requirement_id === rid)"
        :cols="{
          category: t('類別', 'Category'),
          title: t('標題', 'Title'),
          status: t('狀態', 'Status'),
          owner: t('負責人', 'Owner'),
          due: t('期限', 'Due'),
          score: t('分數', 'Score'),
        }"
        ><template #default="{ row }"
          ><button v-if="s.canEdit && r" @click="edit(row)">
            {{ t("修改", "Edit") }}</button
          ><RouterLink v-if="!r" :to="'/requirements/' + row.requirement_id"
            >↗</RouterLink
          ></template
        ></Grid
      >
      <form v-if="s.canEdit && r" class="panel col" @submit.prevent="save">
        <h2>
          {{
            editing
              ? t("修改 RAID", "Edit RAID")
              : t("新增 RAID", "Create RAID")
          }}
        </h2>
        <div class="formGrid">
          <label
            >{{ t("類別", "Category")
            }}<select v-model="draft.category">
              <option
                v-for="v in ['Risk', 'Assumption', 'Issue', 'Dependency']"
                :key="v"
                :value="v"
              >
                {{ s.enumLabel(v) }}
              </option>
            </select></label
          >
          <label
            >{{ t("狀態", "Status")
            }}<select v-model="draft.status">
              <option
                v-for="v in ['Open', 'Monitoring', 'Closed']"
                :key="v"
                :value="v"
              >
                {{ s.enumLabel(v) }}
              </option>
            </select></label
          >
          <label
            v-for="[k, cn, en] in [
              ['title', '標題', 'Title'],
              ['owner', '負責人', 'Owner'],
              ['mitigation', '緩解方式', 'Mitigation'],
              ['evidence', '證據', 'Evidence'],
            ]"
            :key="k"
            >{{ t(cn, en) }}<input required v-model="draft[k]"
          /></label>
          <label
            v-for="[k, cn, en] in [
              ['probability', '可能性', 'Likelihood'],
              ['impact', '影響', 'Impact'],
            ]"
            :key="k"
            >{{ t(cn, en)
            }}<input
              required
              type="number"
              min="1"
              max="5"
              v-model.number="draft[k]"
          /></label>
          <label
            >{{ t("期限", "Due date")
            }}<input type="date" v-model="draft.due" /></label
          ><label
            >{{ t("相依需求", "Dependency")
            }}<select v-model="draft.dependency_id">
              <option :value="null">—</option>
              <option
                v-for="x in items.filter((x) => x.id !== rid)"
                :key="x.id"
                :value="x.id"
              >
                {{ x.title }}
              </option>
            </select></label
          >
        </div>
        <button class="primary">{{ t("儲存 RAID", "Save RAID") }}</button>
      </form>
      <p v-else-if="!r" class="sub">
        {{
          t(
            "先在頁首選擇需求以維護 RAID。",
            "Select a request above to manage RAID.",
          )
        }}
      </p>
      <form
        class="panel row"
        v-if="s.me?.role === 'Admin'"
        @submit.prevent="run('/risks/limits', ratings, 'PUT')"
      >
        <label
          >{{ t("高風險門檻", "High")
          }}<input
            type="number"
            min="2"
            max="25"
            v-model.number="ratings.high" /></label
        ><label
          >{{ t("中風險門檻", "Medium")
          }}<input
            type="number"
            min="1"
            max="24"
            v-model.number="ratings.medium" /></label
        ><button>{{ t("儲存門檻", "Save limits") }}</button>
      </form>
    </template></template
  >
</template>
