import { defineConfig, devices } from "@playwright/test";

/**
 * E2E against the local stack started by scripts/e2e.sh (or BASE_URL for the
 * deployed smoke). No fixed sleeps: web-first assertions only (PLAN.md, Testing).
 */
export default defineConfig({
  testDir: "./tests",
  timeout: 20_000,
  expect: { timeout: 5_000 },
  fullyParallel: true,
  workers: process.env.CI ? 2 : 4,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? [["list"], ["html", { open: "never" }]] : [["list"]],
  use: {
    baseURL: process.env.BASE_URL ?? "http://localhost:3000",
    trace: "retain-on-failure",
    // Chromium only: the demo audience is a Chrome-family browser.
    ...devices["Desktop Chrome"],
  },
  projects: [
    { name: "chromium", use: { ...devices["Desktop Chrome"] } },
    {
      name: "chromium-mobile",
      use: { ...devices["Desktop Chrome"], viewport: { width: 375, height: 812 } },
      testMatch: /golden-flow\.spec\.ts/,
    },
  ],
});
