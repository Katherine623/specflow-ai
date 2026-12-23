import { createApp } from "vue";
import { createRouter, createWebHistory } from "vue-router";
import { createPinia } from "pinia";
import "@fontsource-variable/inter";
import "@fontsource-variable/noto-sans-tc";
import "./style.css";
import "./delivery.css";
import "./rc/style.css";
import "./focus/style.css";
import "./workday.css";
import { routes } from "./rc/nav";
import App from "./App.vue";
const Focus = () => import("./focus/Focus.vue"),
  Dashboard = () => import("./Dashboard.vue");
const router = createRouter({
  history: createWebHistory(),
  scrollBehavior: () => ({ top: 0 }),
  routes: [
    ...routes,
    { path: "/presentation", component: Focus },
    {
      path: "/owner/:part(.*)*",
      redirect: (to) => {
        const target = to.path.replace(/^\/owner(?=\/|$)/, "") || "/";
        if (sessionStorage.getItem("token")) return target;
        return { path: "/login", query: { owner: "1", return: target } };
      },
    },
    { path: "/login", component: Focus },
    { path: "/", component: Focus },
    { path: "/requirements", component: Dashboard },
    { path: "/new", component: () => import("./New.vue") },
    { path: "/requirements/:id", component: () => import("./Review.vue") },
    { path: "/settings", component: () => import("./Settings.vue") },
    {
      path: "/integrations",
      component: () => import("./hub/Integrations.vue"),
    },
    { path: "/:pathMatch(.*)*", redirect: "/" },
  ],
});
// 部署後舊分頁可能找不到已更新的程式檔；重新載入以取得新版（短時間內不重複）。
const reloadKey = "specflow-chunk-reload";
function reloadOnce(path = location.pathname + location.search) {
  const last = JSON.parse(sessionStorage.getItem(reloadKey) || "{}");
  if (last.path === path && Date.now() - last.at < 10000) return false;
  sessionStorage.setItem(reloadKey, JSON.stringify({ path, at: Date.now() }));
  location.assign(path);
  return true;
}
const staleChunk =
  /dynamically imported module|Importing a module script failed|error loading dynamically imported module|Unable to preload CSS/i;
router.onError((error, to) => {
  if (staleChunk.test(String(error?.message || error))) reloadOnce(to.fullPath);
});
window.addEventListener("vite:preloadError", (event) => {
  if (reloadOnce()) event.preventDefault();
});
createApp(App).use(createPinia()).use(router).mount("#app");
