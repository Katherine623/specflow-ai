<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import {
  Presentation,
  Sun,
  Moon,
  Globe2,
  ChevronDown,
  X,
  LogOut,
  Settings2,
  Sparkles,
  CircleHelp,
  CheckCircle2,
  LoaderCircle,
  Plug,
} from "lucide-vue-next";
import { useStore, initials, ApiError } from "./store";
import Modal from "./Modal.vue";
import OwnerLogin from "./OwnerLogin.vue";
import PublicShell from "./PublicShell.vue";
import { clearPrivateSession, observeOwner, lockOwner } from "./owner";
import Access from "./rc/Access.vue";
import Assistant from "./focus/Assistant.vue";
import Nav from "./rc/Nav.vue";

const s = useStore(),
  { t } = s,
  route = useRoute(),
  router = useRouter();
const dark = ref(localStorage.theme === "dark");
watch(
  dark,
  (v) => {
    localStorage.theme = v ? "dark" : "light";
    document.documentElement.classList.toggle("dark", v);
  },
  { immediate: true },
);
const modal = ref(""),
  ownerEntry = computed(
    () =>
      route.query.owner === "1" || (route.path === "/login" && s.ownerLocked),
  ),
  loginEntry = computed(() => route.path === "/login" && !ownerEntry.value),
  publicMode = computed(
    () =>
      s.ready &&
      !s.me &&
      !ownerEntry.value &&
      !loginEntry.value &&
      !s.access.owner,
  );
watch(
  () => s.en,
  (v) => {
    localStorage.lang = v ? "en" : "zh";
    document.documentElement.lang = v ? "en" : "zh-Hant";
  },
  { immediate: true },
);
const slow = ref(false);
onMounted(async () => {
  const timer = window.setTimeout(() => (slow.value = true), 3000);
  try {
    await s.init();
    if (s.access.owner) observeOwner(s.access.expires_in);
  } finally {
    window.clearTimeout(timer);
  }
});
watch(
  () => route.fullPath,
  () => {
    modal.value = "";
  },
);
// 回到總覽；有未儲存的修改且使用者選擇留下時回傳 false。
async function leaveCurrentPage() {
  return route.path === "/" || !(await router.push("/"));
}
// 撤銷伺服器上的登入；無論成功與否，此分頁都會清除權杖與使用者。
async function revokeSession() {
  try {
    await s.api("/logout", "POST");
    return true;
  } catch (e) {
    return e instanceof ApiError && e.status === 401;
  } finally {
    s.endSession();
  }
}
async function signOut() {
  if (!(await leaveCurrentPage())) return;
  modal.value = "";
  const revoked = await revokeSession();
  if (s.access.owner) {
    try {
      await lockOwner();
      clearPrivateSession();
      location.replace("/");
    } catch {
      s.error = t(
        "無法確認登出，請連線後重試。",
        "Unable to sign out. Reconnect and try again.",
      );
    }
    return;
  }
  sessionStorage.signedOut = "1";
  s.error = revoked
    ? ""
    : t(
        "已在此裝置登出，但無法連線到伺服器撤銷登入。",
        "Signed out on this device, but the server couldn't be reached to revoke the session.",
      );
}
async function presentationMenu() {
  if (!(await leaveCurrentPage())) return;
  await revokeSession();
  location.replace("/presentation");
}
const alternate = computed(() => {
  if (!s.access.owner || !s.me) return;
  return s.me.slug === "delivery-lab"
    ? s.accounts.find((a) => a.slug === "workday" && a.demo && a.role === "PM")
    : s.accounts.find((a) => a.slug === "delivery-lab" && !a.demo);
});
async function switchAccount(id: string) {
  if (!(await leaveCurrentPage())) return;
  modal.value = "";
  await revokeSession();
  sessionStorage.signedOut = "1";
  try {
    await s.login(id);
  } catch {
    // 錯誤訊息由共用提示列顯示。
  }
}
</script>
<template>
  <div v-if="s.busy" class="loading"></div>
  <div
    v-if="s.error || s.notice"
    :class="['toast', { bad: s.error }]"
    role="alert"
  >
    <CheckCircle2 v-if="!s.error" />{{ s.error || s.notice
    }}<button
      class="ghost"
      :aria-label="t('關閉提示', 'Dismiss')"
      @click="s.error = s.notice = ''"
    >
      <X />
    </button>
  </div>
  <div v-if="!s.ready" class="center">
    <LoaderCircle class="spin" />
    {{ t("正在開啟工作區…", "Opening your workspace…") }}
    <small v-if="slow">{{
      t(
        "工作區閒置後首次開啟需要一些時間，請稍候。",
        "Waking up after inactivity. Please wait.",
      )
    }}</small>
  </div>
  <PublicShell v-else-if="publicMode" />
  <div v-else-if="s.me" class="shell enterprise">
    <section class="main">
      <header class="top">
        <div class="topInner">
          <RouterLink to="/" class="brand" aria-label="SpecFlow AI"
            ><img src="/logo.svg" alt="" /><span
              >SpecFlow <b>AI</b></span
            ></RouterLink
          >
          <Nav />
          <div class="row tools">
            <button
              class="assistantToggle"
              :aria-label="t('AI 助手', 'AI Assistant')"
              @click="modal = 'assistant'"
            >
              <Sparkles /><span>{{ t("AI 助手", "AI Assistant") }}</span>
            </button>

            <span class="org"
              ><span>{{ s.displayName(s.me.org) }}</span></span
            >
            <span class="divider"></span
            ><button class="ghost" aria-label="Language" @click="s.en = !s.en">
              <Globe2 />{{ s.en ? "EN" : "繁中" }}
            </button>
            <span class="divider"></span
            ><button
              class="ghost profile"
              aria-label="Profile"
              @click="modal = 'user'"
            >
              <i class="avatar">{{ initials(s.me.name) }}</i><span
                >{{ s.me.name }}<small>{{ s.me.role }}</small></span
              ><ChevronDown class="tiny" />
            </button>
          </div>
        </div>
      </header>
      <main @weekly="modal = 'weekly'" @ask="modal = 'assistant'">
        <RouterView :key="route.path + s.me.id" />
      </main>
    </section>
    <Assistant
      v-if="modal === 'assistant' || modal === 'weekly'"
      :weekly="modal === 'weekly'"
      @close="modal = ''"
    />
    <Modal
      v-if="modal === 'help'"
      :title="t('快速導覽', 'Quick guide')"
      @close="modal = ''"
      ><ol class="steps">
        <li>
          {{
            t(
              "新增需求，貼上客戶原文或會議紀錄。",
              "Paste a customer message or meeting notes.",
            )
          }}
        </li>
        <li>
          {{
            t(
              "執行分析，確認客戶尚未回答的問題。",
              "Analyze, answer blocking questions, then regenerate.",
            )
          }}
        </li>
        <li>
          {{
            t(
              "核對引用與驗收條件，儲存編輯再核准。",
              "Check sources and acceptance criteria, save edits and approve.",
            )
          }}
        </li>
        <li>
          {{
            t(
              "指派任務並確認期限，有串接 Jira 時再確認建單。",
              "Assign tasks and dates. Confirm Jira creation if connected.",
            )
          }}
        </li>
      </ol></Modal
    >
    <Modal
      v-if="modal === 'user'"
      :title="t('帳號與組織', 'Account & organization')"
      @close="modal = ''"
    >
      <p class="muted">
        {{ s.me.name }} · {{ s.displayName(s.me.org) }} · {{ s.me.role }}
      </p>
      <p v-if="s.access.owner && s.me.slug === 'workday'" class="sampleInfo">
        {{
          t(
            "此工作區使用情境資料，不含真實客戶或專案，不會寫入 Jira。確認使用 Bedrock 後按用量計費。",
            "This workspace uses training data with no real customers or projects. Tickets stay in SpecFlow. Confirmed Bedrock requests incur usage charges.",
          )
        }}
      </p>
      <p v-else-if="s.me.slug === 'delivery-lab'" class="sampleInfo">
        {{
          t(
            "此工作區連接外部測試系統。AI 分析確認後送至東京 Bedrock，按用量計費。",
            "This workspace connects to external test systems. Confirmed AI requests use Bedrock in Tokyo and incur usage charges.",
          )
        }}
      </p>
      <p v-else-if="s.me.owner_bedrock" class="sampleInfo">
        {{
          t(
            "AI 分析需確認後才會送至東京區 Amazon Bedrock，按用量計費。工單由 SpecFlow 內建工單追蹤管理。",
            "AI analysis runs on Amazon Bedrock (Tokyo) only after you confirm and is billed per use. Issues are managed in the SpecFlow issue tracker.",
          )
        }}
      </p>
      <p v-else-if="s.me.demo || s.access.single_user" class="sampleInfo">
        {{
          t(
            "工單與同步都在 SpecFlow 內處理，不會寫入外部系統。",
            "Issues and sync stay in SpecFlow. Nothing is written to external systems.",
          )
        }}
      </p>
      <div class="col accountNav">
        <button
          v-if="alternate"
          :disabled="!!s.busy"
          @click="switchAccount(alternate.id)"
        >
          {{ t("切換至", "Switch to") }} {{ alternate.org }}
        </button>
        <RouterLink to="/settings" @click="modal = ''"
          ><Settings2 />{{ t("設定", "Settings") }}</RouterLink
        >
        <RouterLink to="/integrations" @click="modal = ''"
          ><Plug />{{ t("整合中心", "Integrations") }}</RouterLink
        >
        <button v-if="s.access.owner" @click="presentationMenu">
          <Presentation />{{ t("私人展示選單", "Presentation menu") }}
        </button>
        <button aria-label="Theme" @click="dark = !dark">
          <Sun v-if="dark" /><Moon v-else />{{
            t("切換明暗模式", "Switch theme")
          }}
        </button>
        <button @click="modal = 'help'">
          <CircleHelp />{{ t("使用指南", "Quick guide") }}
        </button>
      </div>
      <details
        class="switchWorkspace"
        v-if="s.me.demo && s.accounts.length > 1"
      >
        <summary>
          {{ t("切換帳號", "Switch account") }}
        </summary>
        <button
          v-for="a in s.accounts"
          :key="a.id"
          class="option"
          :disabled="a.id === s.me.id || !!s.busy"
          @click="switchAccount(a.id)"
        >
          {{ s.displayName(a.org) }} · {{ a.name }} <b>{{ a.role }}</b>
        </button>
      </details>
      <button class="mt-4" @click="signOut">
        <LogOut />{{ t("登出", "Sign out") }}
      </button></Modal
    >
  </div>
  <OwnerLogin
    v-else-if="ownerEntry || s.access.owner || !Object.keys(s.access).length"
  />
  <Access v-else />
</template>
