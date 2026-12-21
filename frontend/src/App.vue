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
} from "lucide-vue-next";
import { useStore, initials } from "./store";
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
  token = ref(""),
  ownerEntry = computed(
    () =>
      route.query.owner === "1" ||
      (route.path === "/login" && s.ownerLocked),
  ),
  loginEntry = computed(
    () => route.path === "/login" && !ownerEntry.value,
  ),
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
async function change(id?: string, signout = false, choose = false) {
  if (signout && s.access.owner) {
    if (route.path !== "/" && (await router.push("/"))) return;
    try {
      await s.api("/logout", "POST");
    } catch {
      // 即使工作區的登入已過期，也要鎖定擁有者入口。
      if (choose) return;
    }
    sessionStorage.removeItem("token");
    if (choose) {
      location.replace("/presentation");
      return;
    }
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
  if (s.me) {
    if (route.path !== "/" && (await router.push("/"))) return;
    await s.api("/logout", "POST");
    s.me = null;
    sessionStorage.removeItem("token");
    sessionStorage.signedOut = "1";
    sessionStorage.removeItem("rcScenario");
  }
  modal.value = "";
  if (!signout) {
    try {
      await s.login(id, token.value);
      token.value = "";
    } catch {
      return;
    }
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
    }}<button class="ghost" @click="s.error = s.notice = ''"><X /></button>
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

            <button
              class="ghost"
              aria-label="Theme"
              :title="t('切換明暗模式', 'Switch theme')"
              @click="dark = !dark"
            >
              <Sun v-if="dark" /><Moon v-else />
            </button>
            <button class="ghost org" @click="modal = 'user'">
              <span>{{ s.me.org }}</span>
              <small v-if="s.me.demo" class="sampleLabel">{{
                t("範例資料", "Sample data")
              }}</small>
            </button>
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
      <p class="muted">{{ s.me.name }} · {{ s.me.org }} · {{ s.me.role }}</p>
      <p v-if="s.me.demo" class="sampleInfo">
        {{
          t(
            "範例工作區使用虛構資料，外部服務為模擬環境。",
            "This sample workspace uses fictional data and simulated services.",
          )
        }}
      </p>
      <div class="col accountNav">
        <RouterLink v-if="s.me.demo" to="/demo" @click="modal = ''">{{
          t("管理範例資料", "Sample data management")
        }}</RouterLink>
        <button v-if="s.access.owner" @click="change(undefined, true, true)">
          <Presentation />{{ t("私人展示選單", "Presentation menu") }}
        </button>
        <RouterLink to="/settings" @click="modal = ''">{{
          t("工作區設定", "Workspace settings")
        }}</RouterLink>
        <RouterLink to="/advanced" @click="modal = ''"
          ><Settings2 />{{ t("設定與進階功能", "Settings & more") }}</RouterLink
        >
        <RouterLink
          v-if="s.me.role === 'Admin'"
          to="/users"
          @click="modal = ''"
          >{{ t("成員與角色", "Users and roles") }}</RouterLink
        >
        <button class="compactTheme" @click="dark = !dark">
          <Sun v-if="dark" /><Moon v-else />{{
            t("切換明暗模式", "Switch theme")
          }}
        </button>
        <button @click="modal = 'help'">
          <CircleHelp />{{ t("使用指南", "Quick guide") }}
        </button>
      </div>
      <details class="switchWorkspace" v-if="s.me.demo">
        <summary>
          {{ t("切換範例工作區與角色", "Switch sample workspace and role") }}
        </summary>
        <button
          v-for="a in s.accounts"
          :key="a.id"
          class="option"
          :disabled="a.id === s.me.id || !!s.busy"
          @click="change(a.id)"
        >
          {{ a.org }} · {{ a.name }} <b>{{ a.role }}</b>
        </button>
      </details>
      <button class="mt-4" @click="change(undefined, true)">
        <LogOut />{{ t("登出", "Sign out") }}
      </button></Modal
    >
  </div>
  <OwnerLogin
    v-else-if="
        ownerEntry ||
      s.access.owner ||
      !Object.keys(s.access).length
    "
  />
  <Access v-else />
</template>
