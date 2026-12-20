<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import {
  Sun,
  Moon,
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
} from "lucide-vue-next";
import { useStore, initials } from "./store";
import Modal from "./Modal.vue";
import Access from "./rc/Access.vue";
import Nav from "./rc/Nav.vue";
import { menu } from "./rc/nav";
const s = useStore(),
  { t } = s,
  route = useRoute(),
  router = useRouter();
const active = computed(
  () => menu.find((x) => x[0] === "/" + route.path.split("/")[1]) || menu[0],
);
const dark = ref(localStorage.theme === "dark");
watch(
  dark,
  (v) => {
    localStorage.theme = v ? "dark" : "light";
    document.documentElement.classList.toggle("dark", v);
  },
  { immediate: true },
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
watch(
  () => route.path,
  () => {
    if (innerWidth <= 1120) collapsed.value = false;
  },
);
async function change(id?: string, signout = false) {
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
    <LoaderCircle class="spin" /> {{ t("載入中", "Loading") }}
  </div>
  <div v-else-if="s.me" class="shell" :class="{ collapsed }">
    <aside>
      <RouterLink to="/" class="brand"
        ><img src="/logo.svg" alt="SpecFlow AI" /><span
          >SpecFlow <b>AI</b></span
        ></RouterLink
      >
      <Nav />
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
          <div v-if="!s.me.demo">
            <strong>{{
              t("工作區設定", "Workspace settings")
            }}</strong><small>{{ s.me.org }}</small>
          </div>
          <div v-else>
            <strong>{{
              s.me.ai === "Mock" && s.me.jira === "Mock"
                ? "Mock Mode"
                : "Live Mode"
            }}</strong><small>AI · {{ s.me.ai }}　Jira · {{ s.me.jira }}</small>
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
          ><ChevronRight class="crumb" /><strong>{{
            t(active[1], active[2])
          }}</strong>
        </div>
        <div class="row tools">
          <button
            class="ghost"
            aria-label="Theme"
            :title="t('切換明暗模式', 'Switch theme')"
            @click="dark = !dark"
          >
            <Sun v-if="dark" /><Moon v-else />
          </button>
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
            <i class="avatar">{{ initials(s.me.name) }}</i><span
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
              "新增需求，貼上客戶原文或會議紀錄。",
              "Paste a customer message or meeting notes.",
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
      <h3 v-if="s.me.demo">Demo Login</h3>
      <button
        v-for="a in s.me.demo ? s.accounts : []"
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
  <Access v-else />
</template>
