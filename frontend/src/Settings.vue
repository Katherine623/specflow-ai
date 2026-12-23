<script setup lang="ts">
import { ref, onMounted } from "vue";
import { useStore, type Data } from "./store";
import {
  Cable,
  KeyRound,
  Plug,
  Save,
  UserMinus,
  UserPlus,
} from "lucide-vue-next";
import Modal from "./Modal.vue";
const s = useStore(),
  { t } = s,
  roles = ["Admin", "PM", "Engineer", "Viewer"];
const members = ref<Data[]>([]),
  org = ref({
    name: String(s.me?.org || ""),
    jira_enabled: Boolean(s.me?.jira_enabled),
  }),
  newMember = ref({ name: "", email: "", role: "Viewer" }),
  secret = ref(""),
  secretFor = ref(""),
  disabling = ref<Data>(),
  disableError = ref("");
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
// 邀請碼只顯示一次；重新整理頁面後即無法再次取得。
function reveal(name: string, token: unknown) {
  secret.value = typeof token === "string" ? token : "";
  secretFor.value = name;
}
async function add() {
  const name = newMember.value.name;
  reveal(name, (await s.api("/members", "POST", newMember.value)).token);
  newMember.value = { name: "", email: "", role: "Viewer" };
  await load();
}
async function regenerate(m: Data) {
  reveal(
    m.name,
    (await s.api("/members/" + encodeURIComponent(m.id) + "/invite", "POST"))
      .token,
  );
  await load();
}
function askDisable(m: Data) {
  disableError.value = "";
  disabling.value = m;
}
async function disable() {
  const m = disabling.value;
  if (!m || s.busy) return;
  disableError.value = "";
  try {
    await s.api("/members/" + encodeURIComponent(m.id), "DELETE");
    disabling.value = undefined;
    if (secretFor.value === m.name) secret.value = "";
    s.success(t("已停用 ", "Disabled ") + m.name);
    await load();
  } catch {
    disableError.value = s.error;
    s.error = "";
  }
}
async function test() {
  const x = await s.api("/jira/test");
  if (x.jira !== "Live") {
    s.success(
      t(
        "內建工單追蹤運作正常，未連接外部 Jira。",
        "The built-in issue tracker is working. No external Jira is connected.",
      ),
    );
    return;
  }
  s.success(
    "Jira · " +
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
      <p>{{ s.displayName(s.me.org) }} · {{ s.me.name }} · {{ s.me.role }}</p>
      <p v-if="s.me.demo || s.access.single_user" class="sampleInfo">
        {{
          t(
            "工單與同步由 SpecFlow 內建工單追蹤處理，不會寫入外部系統。",
            "Issues and sync run in the SpecFlow issue tracker. Nothing is written to external systems.",
          )
        }}
      </p>
    </div>
    <section class="panel pad">
      <h2>{{ t("服務連線", "Integrations") }}</h2>
      <dl class="serviceList">
        <div>
          <dt>{{ t("AI 分析引擎", "AI analysis engine") }}</dt>
          <dd>{{ s.analysisSource(s.me.ai) }}</dd>
        </div>
        <div>
          <dt>Jira</dt>
          <dd>{{ s.jiraStatus() }}</dd>
        </div>
      </dl>
      <p class="muted">
        {{
          t(
            "由管理員在伺服器設定模型及 Jira 專案。設定完成後仍需驗證連線。",
            "An administrator configures the model and Jira project on the server. Verify access after setup.",
          )
        }}
      </p>
      <div class="row wrap">
        <button
          v-if="s.canEdit && (s.me.demo || s.me.jira === 'Live')"
          :disabled="!!s.busy"
          @click="test"
        >
          <Cable />{{
            s.me.jira === "Live"
              ? t("測試 Jira 連線", "Test Jira connection")
              : t("檢查工單設定", "Check issue settings")
          }}
        </button>
        <RouterLink to="/integrations" class="btn"
          ><Plug />{{ t("前往整合中心", "Open integrations") }}</RouterLink
        >
      </div>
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
              : t("啟用內建工單追蹤", "Enable the built-in issue tracker")
          }}</label
        ><button :disabled="!!s.busy">
          <Save />{{ t("儲存設定", "Save settings") }}
        </button>
      </form>
      <section class="panel pad">
        <h2>{{ t("成員與角色", "Members & roles") }}</h2>
        <div
          v-for="m in members"
          :key="m.id"
          class="row between wrap member"
          :class="{ disabled: m.disabled }"
        >
          <span class="memberName"
            >{{ m.name
            }}<span v-if="m.disabled" class="memberState">{{
              t("已停用", "Disabled")
            }}</span
            ><span v-else-if="m.pending" class="memberState pending">{{
              t("待啟用", "Pending")
            }}</span></span
          >
          <div class="row wrap memberTools">
            <select
              :value="m.role"
              :aria-label="t(m.name + ' 的角色', 'Role for ' + m.name)"
              :disabled="m.disabled || m.id === s.me.id || !!s.busy"
              @change="role(m, $event)"
            >
              <option v-for="r in roles" :key="r">{{ r }}</option>
            </select>
            <button
              v-if="m.pending && !m.disabled"
              :disabled="!!s.busy"
              @click="regenerate(m)"
            >
              <KeyRound />{{ t("重新產生邀請碼", "New invitation code") }}
            </button>
            <button
              v-if="!m.disabled && m.id !== s.me.id"
              class="ghost"
              :disabled="!!s.busy"
              :aria-label="t('停用 ' + m.name, 'Disable ' + m.name)"
              @click="askDisable(m)"
            >
              <UserMinus />{{ t("停用", "Disable") }}
            </button>
          </div>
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
        <p v-if="secret" class="warn" role="status">
          {{
            t(
              secretFor + " 的邀請碼只顯示一次，請立即複製並私下提供",
              "Invitation code for " +
                secretFor +
                " is shown only once. Copy it now and share it privately",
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
    <Modal
      v-if="disabling"
      :title="t('停用成員', 'Disable member')"
      @close="disabling = undefined"
    >
      <p>
        {{
          t(
            "確定要停用「" +
              disabling.name +
              "」嗎？停用後此帳號無法登入，現有登入也會失效。",
            "Disable " +
              disabling.name +
              "? The account can no longer sign in and active sessions end.",
          )
        }}
      </p>
      <p v-if="disableError" class="warn" role="alert">{{ disableError }}</p>
      <div class="actions">
        <button @click="disabling = undefined">
          {{ t("取消", "Cancel") }}</button><button
          class="primary"
          :disabled="!!s.busy"
          @click="disable"
        >
          {{ t("確認停用", "Disable") }}
        </button>
      </div>
    </Modal>
  </div>
</template>
<style scoped>
.serviceList {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 8px;
  margin: 12px 0;
}
.serviceList div {
  display: flex;
  flex-wrap: wrap;
  gap: 6px 12px;
}
.serviceList dt {
  min-width: 110px;
  color: var(--muted);
}
.serviceList dd {
  margin: 0;
  font-weight: 550;
  text-align: left;
}
.memberName {
  display: inline-flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}
.memberState {
  border-radius: 999px;
  padding: 2px 9px;
  font-size: 12px;
  background: var(--soft);
  color: var(--muted);
}
.memberState.pending {
  color: var(--purple);
  background: var(--tint);
}
.member.disabled .memberName {
  color: var(--muted);
}
.memberTools {
  gap: 8px;
}
</style>
