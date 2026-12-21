import { defineConfig } from "vite";
import vue from "@vitejs/plugin-vue";
import tailwindcss from "@tailwindcss/vite";
export default defineConfig({
  plugins: [
    vue(),
    tailwindcss(),
    {
      name: "specflow-release",
      transformIndexHtml() {
        const sha = process.env.GITHUB_SHA || "";
        if (!/^[a-f0-9]{40}$/.test(sha)) return;
        return [
          {
            tag: "meta",
            attrs: { name: "specflow-release", content: sha },
            injectTo: "head" as const,
          },
        ];
      },
    },
  ],
  build: {
    rollupOptions: {
      output: {
        manualChunks(id) {
          if (id.includes("node_modules/zrender/")) return "zrender";
          if (id.includes("node_modules/echarts/")) return "echarts";
        },
      },
    },
  },
  server: {
    host: "127.0.0.1",
    proxy: { "/api": process.env.API_PROXY || "http://127.0.0.1:8000" },
  },
  test: { environment: "jsdom", include: ["src/**/*.test.ts"] },
});
