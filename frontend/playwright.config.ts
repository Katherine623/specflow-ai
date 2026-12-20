import { defineConfig } from "@playwright/test";
const ui = Number(process.env.E2E_UI_PORT || 5174),
  api = Number(process.env.E2E_API_PORT || 8010);
const python =
  process.platform === "win32" ? ".venv\\Scripts\\python.exe" : "python";
export default defineConfig({
  testDir: "e2e",
  outputDir: process.env.E2E_OUTPUT || "test-results",
  workers: 1,
  timeout: 60000,
  expect: { timeout: 10000 },
  use: {
    baseURL: "http://127.0.0.1:" + ui,
    viewport: { width: 1440, height: 960 },
    screenshot: "only-on-failure",
    trace: "retain-on-failure",
  },
  webServer: [
    {
      command: python + " test_server.py",
      cwd: "../backend",
      url: "http://127.0.0.1:" + api + "/api/health",
      timeout: 90000,
    },
    {
      command: "npm run dev -- --port " + ui + " --strictPort",
      url: "http://127.0.0.1:" + ui,
      env: { API_PROXY: "http://127.0.0.1:" + api },
      timeout: 60000,
    },
  ],
});
