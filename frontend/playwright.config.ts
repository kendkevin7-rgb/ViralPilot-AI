import { existsSync } from "node:fs";
import path from "node:path";

import { defineConfig, devices } from "@playwright/test";

const backendDir = path.resolve(__dirname, "../backend");

function resolvePython(): string {
  const candidates =
    process.platform === "win32"
      ? [path.join(backendDir, ".venv", "Scripts", "python.exe"), "python"]
      : [path.join(backendDir, ".venv", "bin", "python"), "python3"];
  for (const candidate of candidates) {
    if (!candidate.includes(path.sep) || existsSync(candidate)) {
      return candidate;
    }
  }
  return "python3";
}

const python = resolvePython();
const quote = (value: string) => (/[\s"]/.test(value) ? `"${value}"` : value);

export default defineConfig({
  testDir: "./e2e",
  timeout: 90_000,
  expect: { timeout: 15_000 },
  fullyParallel: false,
  workers: 1,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? [["list"], ["html", { open: "never" }]] : "list",
  use: {
    baseURL: "http://127.0.0.1:3000",
    trace: "on-first-retry",
    screenshot: "only-on-failure",
  },
  webServer: [
    {
      command: [
        `${quote(python)} -m alembic upgrade head`,
        `${quote(python)} seed.py --demo --plan BUSINESS`,
        `${quote(python)} -m uvicorn app.main:app --port 8000`,
      ].join(" && "),
      cwd: backendDir,
      url: "http://127.0.0.1:8000/api/v1/health/ready",
      reuseExistingServer: !process.env.CI,
      timeout: 180_000,
      env: {
        DATABASE_URL: "sqlite:///./e2e.db",
        JWT_SECRET: "playwright-e2e-secret-key-0123456789abcdef",
        PUBLISHER_WORKER_ENABLED: "false",
        EMAIL_BACKEND: "console",
      },
    },
    {
      command: "npm run dev",
      url: "http://127.0.0.1:3000",
      reuseExistingServer: !process.env.CI,
      timeout: 180_000,
    },
  ],
  projects: [
    {
      name: "chromium",
      use: { ...devices["Desktop Chrome"] },
    },
  ],
});
