<script setup lang="ts">
import { ref, reactive, computed } from "vue";
import { useRouter } from "vue-router";
import {
  ArrowRight,
  Globe2,
  KeyRound,
  Layers3,
  CheckCircle2,
} from "lucide-vue-next";
import { useStore } from "../store";
const s = useStore(),
  { t } = s,
  router = useRouter();
const tab = ref("sign-in"),
  email = ref(""),
  password = ref(""),
  code = ref("");
const form = reactive({ organization: "", name: "" });
const options = computed(() => [
  ["sign-in", t("登入", "Sign in")],
  ...(s.access.signup ? [["create", t("建立工作區", "Create workspace")]] : []),
  ["activate", t("接受邀請", "Accept invitation")],
]);
function select(k: string) {
  tab.value = k;
  password.value = "";
  code.value = "";
  s.error = "";
}
async function submit(demoId?: string) {
  if (s.busy) return;
  try {
    if (demoId) await s.login(demoId);
    else if (tab.value === "token") await s.login(undefined, code.value.trim());
    else {
      const body = {
        email: email.value.trim(),
        password: password.value,
        ...(tab.value === "create" ? form : {}),
        ...(tab.value === "activate" ? { invitation: code.value.trim() } : {}),
      };
      const result = await s.api("/access/" + tab.value, "POST", body);
      await s.login(undefined, result.token);
    }
    sessionStorage.removeItem("signedOut");
    await router.replace(demoId ? "/demo" : "/");
  } catch {
    password.value = "";
  }
}
</script>
<template>
  <div class="accessShell">
    <header class="row between">
      <div class="brand">
        <img src="/logo.svg" alt="" /><span>SpecFlow <b>AI</b></span>
      </div>
      <button class="ghost" aria-label="Language" @click="s.en = !s.en">
        <Globe2 />{{ s.en ? "繁中" : "EN" }}
      </button>
    </header>
    <main class="accessMain">
      <section class="intro">
        <small>SPECFlow · {{ t("團隊工作區", "TEAM WORKSPACE") }}</small>
        <h1>
          {{
            t(
              "從客戶需求，追到團隊交付。",
              "Track a request from intake to delivery.",
            )
          }}
        </h1>
        <p>
          {{
            t(
              "把需求、負責人和截止日期放在一起，讓下一步一目了然。",
              "Keep requests, owners and deadlines together so everyone knows what comes next.",
            )
          }}
        </p>
        <div
          v-for="[icon, cn, en] in [
            [
              Layers3,
              '用自己的資料建立專案與需求',
              'Start with your own project data',
            ],
            [
              CheckCircle2,
              '分派任務、追蹤受阻原因與驗收結果',
              'Assign work, resolve blockers and review acceptance',
            ],
          ]"
          :key="String(cn)"
          class="row"
        >
          <component :is="icon" />{{ t(String(cn), String(en)) }}
        </div>
      </section>
      <section class="panel authBox">
        <h2>
          {{
            tab === "token"
              ? t("使用登入金鑰", "Use an access token")
              : options.find((x) => x[0] === tab)?.[1]
          }}
        </h2>
        <div class="accessTabs">
          <button
            v-for="[k, name] of options"
            :key="k"
            :class="{ chosen: k === tab }"
            @click="select(k)"
          >
            {{ name }}
          </button>
        </div>
        <form @submit.prevent="submit()">
          <template v-if="tab === 'create'">
            <p class="muted">
              {{
                t(
                  "開始時沒有範例資料。你會成為這個工作區的管理員。",
                  "Start empty as the workspace administrator.",
                )
              }}
            </p>
            <label
              >{{ t("工作區名稱", "Workspace name")
              }}<input
                required
                maxlength="100"
                name="organization"
                v-model.trim="form.organization"
            /></label>
            <label
              >{{ t("你的姓名", "Your name")
              }}<input
                required
                maxlength="80"
                name="name"
                v-model.trim="form.name" /></label
          ></template>
          <label v-if="tab !== 'token'"
            >{{ t("電子郵件", "Email")
            }}<input
              type="email"
              name="email"
              required
              maxlength="200"
              autocomplete="username"
              v-model="email"
          /></label>
          <label v-if="tab === 'activate' || tab === 'token'"
            >{{
              tab === "activate"
                ? t("邀請碼", "Invitation code")
                : t("登入金鑰", "Access token")
            }}<input
              required
              type="password"
              name="code"
              autocomplete="off"
              v-model="code"
          /></label>
          <label v-if="tab !== 'token'"
            >{{ t("密碼", "Password")
            }}<input
              required
              name="password"
              type="password"
              minlength="12"
              maxlength="128"
              :placeholder="t('至少 12 個字元', 'At least 12 characters')"
              :autocomplete="
                tab === 'sign-in' ? 'current-password' : 'new-password'
              "
              v-model="password"
          /></label>
          <button class="primary" :disabled="!!s.busy">
            {{
              tab === "create"
                ? t("建立並進入工作區", "Create and open")
                : tab === "activate"
                  ? t("啟用帳號", "Activate account")
                  : t("登入工作區", "Sign in to workspace")
            }}<ArrowRight />
          </button>
        </form>
        <button v-if="tab !== 'token'" class="ghost" @click="select('token')">
          <KeyRound />{{ t("使用登入金鑰", "Use access token") }}
        </button>
        <details v-if="s.accounts.length">
          <summary>
            {{ t("試用獨立示範環境", "Try the separate demo") }}
          </summary>
          <p class="muted">
            {{
              t(
                "僅供練習，請勿輸入私人或公司資料。",
                "Practice only. Do not enter confidential data.",
              )
            }}
          </p>
          <button
            v-for="a in s.accounts"
            class="option"
            :key="a.id"
            @click="submit(a.id)"
            :disabled="!!s.busy"
          >
            {{ a.org }} · {{ a.name }} <b>{{ a.role }}</b>
          </button>
        </details>
      </section>
    </main>
  </div>
</template>
<style scoped>
.accessShell {
  min-height: 100dvh;
  background: radial-gradient(ellipse at 8% 20%, #7468ef12, transparent 65%);
  padding: 0 clamp(18px, 6vw, 110px) 30px;
}
.accessShell header {
  height: 84px;
}
.accessShell .brand {
  padding: 0;
}
.accessMain {
  max-width: 1120px;
  margin: clamp(24px, 9vh, 106px) auto 0;
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(360px, 455px);
  align-items: center;
  gap: 8%;
}
.intro small {
  font-weight: 700;
  color: var(--purple);
  letter-spacing: 2px;
}
.intro h1 {
  max-width: 11em;
  font-size: clamp(32px, 3.9vw, 56px);
  line-height: 1.33;
  letter-spacing: -0.035em;
  margin: 20px 0;
}
.intro p {
  font-size: 17px;
  line-height: 1.9;
  color: var(--muted);
  margin-bottom: 28px;
}
.intro .row {
  gap: 12px;
  margin: 14px 0;
}
.intro svg {
  color: var(--purple);
}
.authBox {
  padding: clamp(18px, 2.6vw, 35px);
  box-shadow: 0 20px 70px #33406511;
}
.authBox h2 {
  font-size: 24px;
  margin: 0 0 20px;
}
.accessTabs {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
  border-bottom: 1px solid var(--line);
}
.accessTabs button {
  padding: 10px 9px;
  background: transparent;
  box-shadow: none;
  font-size: 13px;
  border: 0;
  border-bottom: 2px solid transparent;
  border-radius: 0;
}
.accessTabs .chosen {
  border-color: var(--purple);
  color: var(--purple);
}
.authBox form,
.authBox label {
  display: grid;
  gap: 9px;
}
.authBox form {
  gap: 16px;
  margin: 21px 0 12px;
}
.authBox input {
  width: 100%;
  min-height: 42px;
}
.authBox .primary {
  min-height: 44px;
  justify-content: center;
}
.authBox details {
  margin-top: 14px;
  border-top: 1px solid var(--line);
  padding-top: 17px;
}
.authBox summary,
.authBox .ghost {
  color: var(--muted);
  font-size: 13px;
  cursor: pointer;
}
.authBox .muted {
  font-size: 13px;
  line-height: 1.7;
}
@media (max-width: 810px) {
  .accessMain {
    display: block;
    max-width: 480px;
    margin: 10px auto;
  }
  .intro > :not(h1) {
    display: none;
  }
  .intro h1 {
    font-size: 24px;
    margin: 0 0 18px;
    max-width: none;
  }
  .accessShell header {
    height: 66px;
  }
}
</style>
