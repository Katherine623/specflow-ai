<script setup lang="ts">
import { computed, defineAsyncComponent, ref } from "vue";
import {
  ArrowRight,
  Globe2,
  LayoutDashboard,
  LockKeyhole,
  LogOut,
  Presentation,
  ShieldCheck,
  LoaderCircle,
} from "lucide-vue-next";
import { useStore } from "./store";
import { clearPrivateSession, lockOwner } from "./owner";
import type { Snapshot } from "./portfolio/data";
const Portfolio = defineAsyncComponent(
  () => import("./portfolio/Portfolio.vue"),
);
const s = useStore(),
  { t } = s,
  emailLogin = computed(() => s.access.owner_login === "email"),
  username = ref(emailLogin.value ? "" : "owner"),
  password = ref(""),
  error = ref(""),
  busy = ref(false);
const signedIn = computed(() => s.access.owner && !s.ownerLocked);
const snapshot = ref<Snapshot | null>(null);
const home = () => location.replace("/");
function workspace() {
  sessionStorage.removeItem("signedOut");
  location.replace("/");
}
async function act(mode: "login" | "present" | "logout") {
  if (busy.value) return;
  busy.value = true;
  error.value = "";
  try {
    if (mode === "logout") {
      await lockOwner();
    } else if (mode === "login") {
      const res = await fetch("/api/owner/unlock", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          username: username.value.trim(),
          password: password.value,
        }),
      });
      if (!res.ok) throw Error();
    } else {
      const data = await s.api("/owner/present", "POST");
      clearPrivateSession();
      snapshot.value = data;
      return;
    }
    clearPrivateSession();
    home();
  } catch {
    error.value =
      mode === "login"
        ? t(
            "登入失敗，請檢查帳號、網站密碼及網路。",
            "Check your sign-in details, website password and connection.",
          )
        : t(
            "操作未完成，請檢查網路後重試。",
            "Could not complete this action. Check your connection.",
          );
  } finally {
    password.value = "";
    busy.value = false;
  }
}
</script>
<template>
  <Portfolio v-if="snapshot" :sample="snapshot" @end="home" />
  <div v-else class="privateScreen">
    <header class="row between">
      <div class="brand">
        <img src="/logo.svg" alt="" /><span>SpecFlow <b>AI</b></span>
      </div>
      <button class="ghost" aria-label="Language" @click="s.en = !s.en">
        <Globe2 />{{ s.en ? "繁中" : "English" }}
      </button>
    </header>
    <main>
      <section class="ownerCard">
        <div class="row between">
          <div class="shield"><ShieldCheck /></div>
          <button
            v-if="signedIn"
            class="ghost"
            :disabled="busy"
            @click="act('logout')"
          >
            <LogOut />{{ t("登出", "Sign out") }}
          </button>
        </div>
        <template v-if="signedIn">
          <h1>{{ t("準備好展示了嗎？", "Ready to present?") }}</h1>
          <p class="muted">
            {{
              t(
                "已登入私人工作區。請選擇要開啟的內容。",
                "Signed in to your private workspace. Choose a view.",
              )
            }}
          </p>
          <div class="choices">
            <button class="modeCard" :disabled="busy" @click="act('present')">
              <Presentation /><span
                ><strong>{{ t("開始展示", "Start presentation") }}</strong
                ><small>{{
                  t(
                    "檢視獨立的虛構資料，並登出私人工作區。",
                    "Read-only fictional records. Signs out of the private workspace.",
                  )
                }}</small></span
              ><ArrowRight />
            </button>
            <button class="modeCard" :disabled="busy" @click="workspace">
              <LayoutDashboard /><span
                ><strong>{{ t("進入工作區", "Open workspace") }}</strong
                ><small>{{
                  t(
                    "使用完整功能，會顯示已儲存的資料。",
                    "All tools, including your saved data.",
                  )
                }}</small></span
              ><ArrowRight />
            </button>
          </div>
        </template>
        <template v-else-if="s.ownerLocked">
          <h1>{{ t("登入私人工作區", "Private workspace") }}</h1>
          <p class="muted">
            {{
              emailLogin
                ? t(
                    "請用指定的電子信箱和 SpecFlow AI 網站密碼登入。",
                    "Use your registered email and SpecFlow AI password.",
                  )
                : t("僅限擁有者使用。", "Only the owner can sign in.")
            }}
          </p>
          <form @submit.prevent="act('login')">
            <label
              >{{ emailLogin ? t("電子信箱", "Email") : t("帳號", "Username")
              }}<input
                v-model.trim="username"
                :type="emailLogin ? 'email' : 'text'"
                name="username"
                :placeholder="emailLogin ? t('請輸入電子信箱', 'Enter your email') : undefined"
                autocomplete="username"
                required
                maxlength="254"
                autocapitalize="none"
                spellcheck="false"
            /></label>
            <label
              >{{ t("網站密碼", "Website password")
              }}<input
                type="password"
                name="password"
                v-model="password"
                required
                autocomplete="current-password"
                :placeholder="t('請輸入網站密碼', 'Enter your website password')"
            /></label>
            <button class="primary" :disabled="busy">
              <LoaderCircle v-if="busy" class="spin" /><LockKeyhole v-else />{{
                t("登入", "Sign in")
              }}
            </button>
          </form>
          <details class="recovery">
            <summary>{{ t("忘記密碼？", "Forgot password?") }}</summary>
            <p>
              {{
                t(
                  "在已登入 AWS 的管理電腦上，開啟專案資料夾的「設定網站密碼.cmd」。設定新密碼後，請用原帳號重新登入。",
                  "On your AWS-authorized computer, open 設定網站密碼.cmd in the project folder. Set a new website password and sign in with the same account.",
                )
              }}
            </p>
          </details>
        </template>
        <template v-else>
          <h1>{{ t("無法連接工作區", "Workspace unavailable") }}</h1>
          <button class="primary" @click="home">
            {{ t("重新連線", "Try again") }}
          </button>
        </template>
        <p v-if="error" class="red" role="alert">{{ error }}</p>
      </section>
    </main>
    <footer>
      SpecFlow AI · {{ t("技術專案管理", "Technical project management") }}
    </footer>
  </div>
</template>
<style scoped>
.privateScreen {
  min-height: 100dvh;
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  grid-template-rows: auto 1fr auto;
  background: var(--soft);
}
.privateScreen header {
  padding: 22px clamp(18px, 4.5vw, 76px);
}
.privateScreen main {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  place-items: center;
  padding: 24px 16px;
}
.ownerCard {
  min-width: 0;
  width: min(100%, 414px);
  border: 1px solid var(--line);
  background: var(--owner-card, white);
  border-radius: 22px;
  padding: clamp(25px, 4vw, 36px);
  box-shadow:
    0 16px 50px #3036640c,
    0 3px 8px #22294f06;
}
.shield {
  display: grid;
  place-items: center;
  width: 48px;
  height: 48px;
  border-radius: 14px;
  background: var(--soft);
  color: var(--purple);
}
.shield svg {
  width: 26px;
  height: 26px;
}
h1 {
  font-size: clamp(21px, 6vw, 24px);
  margin: 22px 0 6px;
}
p {
  line-height: 1.65;
  font-size: 14px;
}
form,
.choices {
  display: grid;
  gap: 18px;
  margin-top: 26px;
}
form input,
.primary {
  width: 100%;
  min-width: 0;
  padding: 12px 14px;
  border-radius: 10px;
}
.primary {
  margin-top: 6px;
  font-size: 15px;
}
.recovery {
  margin-top: 18px;
  font-size: 14px;
  color: var(--muted);
}
.recovery summary {
  cursor: pointer;
  color: var(--purple);
}
.recovery p {
  margin-top: 8px;
  overflow-wrap: anywhere;
}
.modeCard {
  justify-content: flex-start;
  text-align: left;
  gap: 14px;
  white-space: normal;
  padding: 18px 15px;
  border-radius: 13px;
}
.modeCard:hover {
  border-color: #837aff;
  background: #756bed0b;
}
.modeCard > svg {
  color: var(--purple);
  width: 21px;
  height: 21px;
}
.modeCard span {
  flex: 1;
}
.modeCard strong {
  font-size: 16px;
}
.modeCard small {
  display: block;
  margin-top: 4px;
  line-height: 1.65;
  font-size: 13px;
  color: var(--muted);
  font-weight: 400;
}
footer {
  text-align: center;
  padding: 24px;
  color: var(--muted);
  font-size: 12px;
}
.red {
  margin-top: 16px;
}
:global(.dark) .privateScreen {
  --owner-bg: #131829;
  --owner-card: #20253a;
  background: #131829;
}
</style>
