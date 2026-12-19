import { defineConfig } from "@playwright/test";
export default defineConfig({
  testDir: "./e2e",
  workers: 1,
  timeout: 90000,
  use: {
    actionTimeout: 8000,
    baseURL: "http://127.0.0.1:5219",
    channel: process.env.CHROME_CHANNEL || undefined,
  },
  webServer: [
    {
      command:
        (process.platform === "win32"
          ? ".venv\\Scripts\\python.exe"
          : ".venv/bin/python") +
        " -m uvicorn --factory app.api.gateway:create_app --port 8039 --log-level warning",
      cwd: "../backend",
      url: "http://127.0.0.1:8039/health",
      env: {
        DATABASE_URL: "sqlite:///:memory:",
        PROVIDER: "fixture",
        ENABLE_CHAOS: "1",
        EMBEDDING: "lexical",
        TENANTS: '{"strata-local":{"name":"demo","admin":true}}',
      },
    },
    {
      command: "npm run dev -- --host 127.0.0.1 --port 5219 --strictPort",
      url: "http://127.0.0.1:5219",
      env: { API_TARGET: "http://127.0.0.1:8039" },
    },
  ],
});
