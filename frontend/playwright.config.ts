import { defineConfig } from "@playwright/test";
const python =
  process.platform === "win32" ? ".venv\\Scripts\\python.exe" : "python";
export default defineConfig({
  testDir: "e2e",
  workers: 1,
  timeout: 60000,
  expect: { timeout: 10000 },
  use: {
    baseURL: "http://127.0.0.1:5174",
    viewport: { width: 1440, height: 960 },
    screenshot: "only-on-failure",
    trace: "retain-on-failure",
  },
  webServer: [
    {
      command: python + " test_server.py",
      cwd: "../backend",
      url: "http://127.0.0.1:8010/api/health",
      timeout: 90000,
    },
    {
      command: "npm run dev -- --port 5174 --strictPort",
      url: "http://127.0.0.1:5174",
      env: { API_PROXY: "http://127.0.0.1:8010" },
      timeout: 60000,
    },
  ],
});
