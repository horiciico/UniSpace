import { defineConfig, devices } from "@playwright/test";
import { BASE_URL, COMPOSE, REPO } from "./helpers/stack";

export default defineConfig({
  testDir: "./tests",
  // One database: one test at a time.
  workers: 1,
  fullyParallel: false,
  // One retry records a trace; a test that passes only then still fails the run.
  retries: 1,
  failOnFlakyTests: true,
  timeout: 60_000,
  expect: { timeout: 10_000 },
  reporter: [["list"], ["html", { open: "never" }]],
  use: {
    ...devices["Desktop Chrome"],
    baseURL: BASE_URL,
    locale: "en-GB",
    timezoneId: "Europe/Bucharest",
    trace: "on-first-retry",
    screenshot: "only-on-failure",
    video: "retain-on-failure",
    // A locator that matches nothing fails on its own, with its name, not at the test timeout.
    actionTimeout: 15_000,
  },
  webServer: {
    // Database, backend and nginx. The seed of the first test fills the database.
    command: `docker ${COMPOSE.join(" ")} up --build`,
    cwd: REPO,
    url: `${BASE_URL}/login`,
    reuseExistingServer: false,
    timeout: 400_000,
  },
  globalTeardown: "./helpers/teardown.ts",
});
