<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { Globe2, Moon, Sun, LockKeyhole } from "lucide-vue-next";
import { useRoute, useRouter } from "vue-router";
import { useStore } from "./store";
import Nav from "./rc/Nav.vue";
import PublicPreview from "./PublicPreview.vue";
import { groups, menu } from "./rc/nav";

const s = useStore();
const route = useRoute();
const router = useRouter();
const dark = ref(localStorage.theme === "dark");
const publicMenu = menu.filter(([path]) => !["/demo", "/evaluation"].includes(path));
const publicGroups = computed(() =>
  groups
    .map(([zh, en], index) => ({
      label: s.t(zh, en),
      links: publicMenu.filter((entry) => entry[4] === index),
    }))
    .filter((group) => group.links.length),
);
function login() {
  router.push({
    path: "/login",
    query: s.ownerLocked ? { owner: "1" } : { auth: "1" },
  });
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
        </section>
        <details class="publicPageNav">
          <summary>
            {{ s.t("查看所有頁面", "Browse all pages") }}
            <small>{{
              s.t("未登入資料會顯示 —", "Signed-out pages show —")
            }}</small>
          </summary>
          <nav :aria-label="s.t('所有頁面', 'All pages')">
            <section v-for="group in publicGroups" :key="group.label">
              <strong>{{ group.label }}</strong>
              <div class="publicPageLinks">
                <RouterLink
                  v-for="entry in group.links"
                  :key="entry[0]"
                  :to="entry[0]"
                  :class="{ selected: route.path === entry[0] }"
                >
                  <component :is="entry[3]" />
                  <span>{{ s.t(entry[1], entry[2]) }}</span>
                </RouterLink>
              </div>
            </section>
          </nav>
        </details>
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
.publicShell .publicLogin svg {
  width: 15px;
  height: 15px;
}
.publicShell .publicPageNav {
  margin-bottom: 22px;
  border: 1px solid var(--line);
  border-radius: 14px;
  background: var(--paper);
}
.publicShell .publicPageNav summary {
  padding: 14px 18px;
  color: var(--ink);
  cursor: pointer;
  font-size: 13px;
  font-weight: 650;
}
.publicShell .publicPageNav summary small {
  margin-left: 8px;
  color: var(--muted);
  font-size: 12px;
  font-weight: 400;
}
.publicShell .publicPageNav > nav {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 16px;
  padding: 0 18px 18px;
}
.publicShell .publicPageNav section {
  display: grid;
  gap: 9px;
  align-content: start;
}
.publicShell .publicPageNav strong {
  color: var(--muted);
  font-size: 12px;
  letter-spacing: 0.04em;
}
.publicShell .publicPageLinks {
  display: grid;
  gap: 4px;
}
.publicShell .publicPageLinks a {
  display: flex;
  align-items: center;
  gap: 8px;
  min-height: 32px;
  padding: 6px 8px;
  border-radius: 8px;
  color: var(--ink);
  font-size: 13px;
}
.publicShell .publicPageLinks a:hover,
.publicShell .publicPageLinks a.selected {
  background: var(--tint);
  color: var(--purple);
}
.publicShell .publicPageLinks svg {
  width: 15px;
  height: 15px;
  flex: 0 0 auto;
}
@media (max-width: 720px) {
  .publicShell .publicNotice {
    align-items: flex-start;
    flex-direction: column;
    gap: 8px;
  }
  .publicShell .publicPageNav > nav {
    grid-template-columns: 1fr 1fr;
  }
}
</style>
