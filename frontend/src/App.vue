<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import {
  LayoutDashboard,
  Files,
  Settings2,
  CirclePlus,
  Globe2,
  ChevronDown,
  Building2,
  ChevronRight,
  X,
  LogOut,
  PanelLeft,
  FlaskConical,
  CircleHelp,
  CheckCircle2,
  LoaderCircle,
  UserRound,
} from "lucide-vue-next";
import { useStore, initials } from "./store";
import Modal from "./Modal.vue";
const s = useStore(),
  { t } = s,
  route = useRoute(),
  router = useRouter();
const nav = computed(
  () =>
    [
      ["/", t("儀表板", "Dashboard"), LayoutDashboard],
      ["/requirements", t("需求清單", "Requirements"), Files],
      ["/new", t("新增需求", "New request"), CirclePlus],
      ["/settings", t("設定", "Settings"), Settings2],
    ] as const,
);
const active = computed(
  () =>
    nav.value.find((x) => x[0] === "/" + route.path.split("/")[1]) ||
    nav.value[0],
);
const collapsed = ref(false),
  modal = ref(""),
  token = ref("");
watch(
  () => s.en,
  (v) => {
    localStorage.lang = v ? "en" : "zh";
    document.documentElement.lang = v ? "en" : "zh-Hant";
  },
  { immediate: true },
);
onMounted(s.init);
async function change(id?: string, signout = false) {
  if (s.me) {
    if (route.path !== "/" && (await router.push("/"))) return;
    await s.api("/logout", "POST");
    s.me = null;
    sessionStorage.removeItem("token");
    sessionStorage.signedOut = "1";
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
    <LoaderCircle class="spin" /> {{ t("載入中", "Loading") }}
  </div>
  <div v-else-if="s.me" class="shell" :class="{ collapsed }">
    <aside>
      <RouterLink to="/" class="brand"
        ><img src="/logo.svg" alt="SpecFlow AI" /><span
          >SpecFlow <b>AI</b></span
        ></RouterLink
      >
      <nav>
        <small>{{ t("工作區", "Workspace") }}</small>
        <template v-for="[to, text, icon] of nav" :key="to"
          ><RouterLink
            v-if="to != '/new' || s.canEdit"
            :title="text"
            :to="to"
            :class="{ selected: active[0] === to }"
            ><component :is="icon" /><span>{{ text }}</span></RouterLink
          ></template
        >
      </nav>
      <div class="sidefoot">
        <button
          class="guide"
          @click="modal = 'help'"
          :title="t('使用指南', 'Quick guide')"
        >
          <CircleHelp /><span>{{ t("使用指南", "Quick guide") }}</span>
        </button>
        <RouterLink class="mode" to="/settings"
          ><FlaskConical />
          <div>
            <strong>{{
              s.me.ai === "Mock" && s.me.jira === "Mock"
                ? "Mock Mode"
                : "Live Mode"
            }}</strong
            ><small>AI · {{ s.me.ai }}　Jira · {{ s.me.jira }}</small>
          </div></RouterLink
        >
      </div>
    </aside>
    <section class="main">
      <header class="top row between">
        <div class="row">
          <button
            class="ghost"
            aria-label="Sidebar"
            @click="collapsed = !collapsed"
          >
            <PanelLeft /></button
          ><span class="divider"></span
          ><span class="crumb">{{ t("工作區", "Workspace") }}</span
          ><ChevronRight class="crumb" /><strong>{{ active[1] }}</strong>
        </div>
        <div class="row tools">
          <button class="ghost org" @click="modal = 'user'">
            <Building2 /><span>{{ s.me.org }}</span
            ><ChevronDown class="tiny" />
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
            <i class="avatar">{{ initials(s.me.name) }}</i
            ><span
              >{{ s.me.name }}<small>{{ s.me.role }}</small></span
            ><ChevronDown class="tiny" />
          </button>
        </div>
      </header>
      <main><RouterView :key="route.path + s.me.id" /></main>
    </section>
    <Modal
      v-if="modal === 'help'"
      :title="t('快速導覽', 'Quick guide')"
      @close="modal = ''"
      ><ol class="steps">
        <li>
          {{
            t(
              "新增需求，載入範例或貼上原文。",
              "Start a new request with an example or paste a customer message.",
            )
          }}
        </li>
        <li>
          {{
            t(
              "執行分析，填答 Blocking 問題再重新分析。",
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
              "預覽 Jira 內容後確認建單。逾時請先對帳。",
              "Preview and confirm Jira creation. Reconcile timeouts first.",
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
      <h3 v-if="s.accounts.length">Demo Login</h3>
      <button
        v-for="a in s.accounts"
        :key="a.id"
        class="option"
        :disabled="a.id === s.me.id || !!s.busy"
        @click="change(a.id)"
      >
        {{ a.org }} · {{ a.name }} <b>{{ a.role }}</b>
      </button>
      <button class="mt-4" @click="change(undefined, true)">
        <LogOut />{{ t("登出", "Sign out") }}
      </button></Modal
    >
  </div>
  <div v-else class="center">
    <div class="panel pad login">
      <div class="brand"><img src="/logo.svg" alt="" />SpecFlow AI</div>
      <h2 class="mb-4">
        {{ s.accounts.length ? "Demo Login" : t("登入工作區", "Sign in") }}
      </h2>
      <button
        v-for="a in s.accounts"
        :key="a.id"
        class="option"
        :disabled="!!s.busy"
        @click="change(a.id)"
      >
        {{ a.org }} · {{ a.name }}<b>{{ a.role }}</b>
      </button>
      <form class="row mt-4" @submit.prevent="change()">
        <input
          v-model="token"
          type="password"
          placeholder="Access token"
          required
        /><button class="primary">
          <UserRound />{{ t("登入", "Sign in") }}
        </button>
      </form>
      <button v-if="s.error" class="mt-4" @click="s.init">
        {{ t("重試", "Retry") }}
      </button>
    </div>
  </div>
</template>
