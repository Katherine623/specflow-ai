<script setup lang="ts">
import { ref, watch } from "vue";
import { Globe2, Moon, Sun, LockKeyhole } from "lucide-vue-next";
import { useRouter } from "vue-router";
import { useStore } from "./store";
import Nav from "./rc/Nav.vue";
import PublicPreview from "./PublicPreview.vue";

const s = useStore();
const router = useRouter();
const dark = ref(localStorage.theme === "dark");
function login() {
  router.push({ path: "/login", query: { owner: "1" } });
}
watch(
  dark,
  (value) => {
    localStorage.theme = value ? "dark" : "light";
    document.documentElement.classList.toggle("dark", value);
  },
  { immediate: true },
);
</script>

<template>
  <div class="shell enterprise publicShell">
    <section class="main">
      <header class="top">
        <div class="topInner">
          <RouterLink to="/" class="brand" aria-label="SpecFlow AI">
            <img src="/logo.svg" alt="" /><span>SpecFlow <b>AI</b></span>
          </RouterLink>
          <Nav />
          <div class="row tools">
            <button
              class="ghost"
              aria-label="Theme"
              :title="s.t('切換明暗模式', 'Switch theme')"
              @click="dark = !dark"
            >
              <Sun v-if="dark" /><Moon v-else />
            </button>
            <button
              class="ghost"
              aria-label="Language"
              @click="s.en = !s.en"
            >
              <Globe2 />{{ s.en ? "EN" : "繁中" }}
            </button>
            <button
              class="btn primary publicLogin"
              @click="login"
            >
              <LockKeyhole />{{ s.t("登入工作區", "Sign in") }}
            </button>
          </div>
        </div>
      </header>
      <main>
        <section class="publicNotice" aria-label="Public preview">
          <div>
            <strong>{{
              s.t("公開預覽模式", "Public preview mode")
            }}</strong>
            <p>
              {{
                s.t(
                  "所有人都能查看頁面；登入後才會載入你的工作區資料。",
                  "Everyone can view the pages. Sign in to load your workspace data.",
                )
              }}
            </p>
          </div>
          <button class="link publicNoticeLogin" @click="login">{{
            s.t("登入後查看資料", "Sign in to view data")
          }}</button>
        </section>
        <PublicPreview />
      </main>
    </section>
  </div>
</template>

<style scoped>
.publicShell .publicNotice {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 18px;
  margin-bottom: 22px;
  padding: 14px 18px;
  border: 1px solid var(--line);
  border-radius: 12px;
  background: var(--tint);
}
.publicShell .publicNotice strong {
  color: var(--navy);
  font-size: 14px;
}
.publicShell .publicNotice p {
  margin-top: 3px;
  color: var(--ink);
  font-size: 13px;
  line-height: 1.5;
}
.publicShell .publicLogin {
  min-height: 38px;
  padding: 7px 12px;
  white-space: nowrap;
}
.publicShell .publicNoticeLogin {
  padding: 0;
  color: var(--purple);
  font-size: 13px;
}
.publicShell .publicLogin svg {
  width: 15px;
  height: 15px;
}
@media (max-width: 720px) {
  .publicShell .publicNotice {
    align-items: flex-start;
    flex-direction: column;
    gap: 8px;
  }
}
</style>
