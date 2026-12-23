<script setup lang="ts">
import { ref, reactive, computed } from "vue";
import { useRouter } from "vue-router";
import { ArrowRight, Globe2, KeyRound } from "lucide-vue-next";
import { useStore } from "../store";
const s = useStore(),
  { t } = s,
  router = useRouter();
const tab = ref("sign-in"),
  email = ref(""),
  password = ref(""),
  code = ref("");
const form = reactive({ organization: "", name: "" });
const singleUser = computed(() => s.access.single_user === true);
const firstLogin = computed(
  () => singleUser.value && s.access.workspace_exists !== true,
);
const options = computed(() => [
  ["sign-in", t("登入", "Sign in")],
  ...(s.access.signup ? [["create", t("建立工作區", "Create workspace")]] : []),
  ...(!singleUser.value
    ? [["activate", t("接受邀請", "Accept invitation")]]
    : []),
]);
function select(k: string) {
  tab.value = k;
  password.value = "";
  code.value = "";
  s.error = "";
}
async function submit(accountId?: string) {
  if (s.busy) return;
  const usingKey = !accountId && tab.value === "token";
  try {
    if (accountId) await s.login(accountId);
    else if (usingKey) await s.exchange(code.value.trim());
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
    await router.replace("/");
  } catch {
    password.value = "";
  } finally {
    // 登入金鑰只用來換取工作階段，不保留在畫面或瀏覽器中。
    if (usingKey) code.value = "";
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
      <section class="panel authBox">
        <h1>
          {{
            tab === "token"
              ? t("使用登入金鑰", "Use an access token")
              : options.find((x) => x[0] === tab)?.[1]
          }}
        </h1>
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
        <p v-if="singleUser" class="muted accessIntro">
          {{
            firstLogin
              ? t(
                  "首次登入會建立你的個人工作區，並載入初始交付資料。",
                  "Your first sign-in creates your workspace with starter delivery records.",
                )
              : t(
                  "這是唯一的工作區登入入口。",
                  "This is the only workspace sign-in.",
                )
          }}
        </p>
        <form @submit.prevent="submit()">
          <template v-if="tab === 'create'">
            <p class="muted">
              {{
                t(
                  "你將成為新工作區的管理員。初始工作區為空白。",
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
                  : firstLogin
                    ? t("進入工作區", "Enter workspace")
                    : t("登入工作區", "Sign in to workspace")
            }}<ArrowRight />
          </button>
        </form>
        <button
          v-if="tab !== 'token' && !singleUser"
          class="ghost"
          @click="select('token')"
        >
          <KeyRound />{{ t("使用登入金鑰", "Use access token") }}
        </button>
        <details v-if="s.accounts.length && !singleUser">
          <summary>
            {{ t("選擇帳號登入", "Sign in with an account") }}
          </summary>
          <p class="muted">
            {{
              t(
                "選擇帳號即可登入，不需輸入密碼。",
                "Choose an account to sign in. No password needed.",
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
  background: var(--soft);
  padding: 0 clamp(18px, 6vw, 110px) 30px;
}
.accessShell header {
  height: 84px;
}
.accessShell .brand {
  padding: 0;
}
.accessMain {
  max-width: 430px;
  margin: clamp(30px, 9vh, 120px) auto;
}
.authBox {
  padding: clamp(18px, 2.6vw, 35px);
  box-shadow: 0 20px 70px #33406511;
}
.authBox h1 {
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
  .accessShell header {
    height: 66px;
  }
}
</style>
