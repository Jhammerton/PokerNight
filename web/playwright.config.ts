import { defineConfig } from "@playwright/test";
if (!process.env.POKERNIGHT_TEST_DATABASE_URL)
  throw new Error("Set POKERNIGHT_TEST_DATABASE_URL to a test database");
export default defineConfig({
  testDir: "./tests",
  timeout: 60000,
  workers: 1,
  expect: { timeout: 8000 },
  use: {
    baseURL: "http://127.0.0.1:8144",
    channel: process.env.POKERNIGHT_BROWSER,
    viewport: { width: 390, height: 844 },
    hasTouch: true,
    isMobile: true,
    trace: "retain-on-failure",
  },
  webServer: {
    command:
      "python -m uvicorn pokernight.api.main:app --port 8144 --host 127.0.0.1 --no-access-log",
    cwd: "..",
    url: "http://127.0.0.1:8144",
    env: { POKERNIGHT_DATABASE_URL: process.env.POKERNIGHT_TEST_DATABASE_URL },
    reuseExistingServer: false,
  },
});
