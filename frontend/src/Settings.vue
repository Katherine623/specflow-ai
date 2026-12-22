<script setup lang="ts">
import { ref, onMounted } from "vue";
import { useStore, type Data } from "./store";
import { Cable, Save, UserPlus } from "lucide-vue-next";
const s = useStore(),
  { t } = s,
  roles = ["Admin", "PM", "Engineer", "Viewer"];
const members = ref<Data[]>([]),
  org = ref({
    name: String(s.me?.org || ""),
    jira_enabled: Boolean(s.me?.jira_enabled),
  }),
  newMember = ref({ name: "", email: "", role: "Viewer" }),
  secret = ref("");
async function load() {
  if (s.me?.role === "Admin") members.value = await s.api("/members");
}
onMounted(load);
async function save() {
  await s.api("/organization", "PATCH", {
    name: org.value.name,
    jira_enabled: org.value.jira_enabled,
  });
  s.me = await s.api("/me");
  s.accounts = await s.api("/accounts");
  s.success(t("已更新設定", "Settings saved"));
}
async function role(m: Data, event: Event) {
  const input = event.target as HTMLSelectElement;
  const value = input.value;
  input.value = m.role;
  if (
    confirm(
      t(
        `確認將 ${m.name} 的角色從 ${m.role} 改為 ${value}？`,
        `Change ${m.name} from ${m.role} to ${value}?`,
      ),
    )
  ) {
    await s.api("/members/" + m.id, "PATCH", { role: value });
    await load();
    s.accounts = await s.api("/accounts");
    s.success(t("角色已更新", "Role updated"));
  }
}
async function add() {
  secret.value = (await s.api("/members", "POST", newMember.value)).token;
  newMember.value = { name: "", email: "", role: "Viewer" };
  await load();
}
async function test() {
  const x = await s.api("/jira/test");
  if (x.jira === "Mock") {
    s.success(
      t(
        "模擬檢查完成，未連接 Jira。",
        "Local check complete. Jira is not connected.",
      ),
    );
    return;
  }
  s.success(
    x.jira +
      " · " +
      x.project_key +
      " · " +
      t("連線與專案檢查成功", "Connection and project validated"),
  );
}
</script>
<template>
  <div v-if="s.me" class="formpage">
    <div class="pageHead">
      <h1>{{ t("設定", "Settings") }}</h1>
      <p>{{ s.me.org }} · {{ s.me.name }} · {{ s.me.role }}</p>
      <p v-if="s.me.demo || s.access.single_user" class="sampleInfo">
        {{
          t(
            "此工作區使用虛構資料，所有工單及同步操作均在工作區內模擬。",
            "This workspace uses fictional records. Issues and sync operations are simulated.",
          )
        }}
      </p>
    </div>
    <section class="panel pad">
      <h2>{{ t("服務連線", "Integrations") }}</h2>
      <p>
        {{ t("需求分析", "Requirement analysis") }} ·
        {{ s.analysisSource(s.me.ai) }}
      </p>
      <p>
        Jira · {{ s.connection(s.me.jira) }}
        <template v-if="s.me.jira === 'Live'">
          · {{ s.me.project_key }}</template
        >
      </p>
      <p class="muted">
        {{
          t(
            "由管理員在伺服器設定模型及 Jira 專案。設定完成後仍需驗證連線。",
            "An administrator configures the model and Jira project on the server. Verify access after setup.",
          )
        }}
      </p>
      <button
        v-if="s.canEdit && (s.me.demo || s.me.jira === 'Live')"
        :disabled="!!s.busy"
        @click="test"
      >
        <Cable />{{
          s.me.jira === "Live"
            ? t("測試 Jira 連線", "Test Jira connection")
            : t("檢查工單流程", "Check local workflow")
        }}
      </button>
    </section>
    <template v-if="s.me.role === 'Admin'">
      <form class="panel pad" @submit.prevent="save">
        <h2>{{ t("組織設定", "Organization settings") }}</h2>
        <label
          >{{ t("名稱", "Name")
          }}<input v-model="org.name" required maxlength="80" /></label
        ><label class="row" v-if="s.me.demo || s.me.jira === 'Live'"
          ><input v-model="org.jira_enabled" type="checkbox" />{{
            s.me.jira === "Live"
              ? t("啟用 Jira 建單", "Enable Jira creation")
              : t("允許在工作區建立工單", "Allow workspace issues")
          }}</label
        ><button :disabled="!!s.busy">
          <Save />{{ t("儲存設定", "Save settings") }}
        </button>
      </form>
      <section class="panel pad">
        <h2>{{ t("成員與角色", "Members & roles") }}</h2>
        <div v-for="m in members" :key="m.id" class="row between member">
          {{ m.name
          }}<select
            :value="m.role"
            :aria-label="t(m.name + ' 的角色', 'Role for ' + m.name)"
            :disabled="m.id === s.me.id || !!s.busy"
            @change="role(m, $event)"
          >
            <option v-for="r in roles" :key="r">{{ r }}</option>
          </select>
        </div>
        <form class="row mt-4 wrap" @submit.prevent="add">
          <input
            v-model="newMember.name"
            :aria-label="t('新成員姓名', 'New member name')"
            required
            :placeholder="t('姓名', 'Name')"
          /><input
            v-model="newMember.email"
            :aria-label="t('新成員電子郵件', 'New member email')"
            type="email"
            placeholder="Email"
            required
          /><select
            v-model="newMember.role"
            :aria-label="t('新成員角色', 'New member role')"
          >
            <option v-for="r in roles" :key="r">{{ r }}</option></select
          ><button :disabled="!!s.busy">
            <UserPlus />{{ t("新增成員", "Add member") }}
          </button>
        </form>
        <p v-if="!s.me.demo" class="muted">
          {{
            t(
              "將一次性邀請碼私下交給受邀者，請對方在登入頁選「接受邀請」設定密碼。",
              "Share the code privately. The invited user can set a password via Accept invitation.",
            )
          }}
        </p>
        <p v-if="secret" class="warn">
          {{
            t(
              "僅顯示一次，請妥善保存登入金鑰",
              "Copy this one-time display of the access token",
            )
          }}
          · <code data-testid="invite">{{ secret }}</code><button
            @click="secret = ''"
          >
            {{ t("隱藏", "Hide") }}
          </button>
        </p>
      </section></template
    >
  </div>
</template>
