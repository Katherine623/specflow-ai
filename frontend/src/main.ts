import { createApp } from "vue";
import { createRouter, createWebHistory } from "vue-router";
import { createPinia } from "pinia";
import "@fontsource-variable/inter";
import "@fontsource-variable/noto-sans-tc";
import "./style.css";
import "./delivery.css";
import "./rc/style.css";
import { routes } from "./rc/nav";
import App from "./App.vue";
import Dashboard from "./Dashboard.vue";
const router = createRouter({
  history: createWebHistory(),
  scrollBehavior: () => ({ top: 0 }),
  routes: [
    ...routes,
    { path: "/login", component: Dashboard },
    { path: "/", component: Dashboard },
    { path: "/requirements", component: Dashboard },
    { path: "/new", component: () => import("./New.vue") },
    { path: "/requirements/:id", component: () => import("./Review.vue") },
    { path: "/settings", component: () => import("./Settings.vue") },
    { path: "/:pathMatch(.*)*", redirect: "/" },
  ],
});
createApp(App).use(createPinia()).use(router).mount("#app");
