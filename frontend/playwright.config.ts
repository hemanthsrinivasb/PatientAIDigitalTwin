import { defineConfig, devices } from "@playwright/test";

/** Needs the app running with demo data: scripts\setup.ps1 -Demo, then scripts\start.ps1 -ForTests
 *  (without -ForTests the API's rate limits refuse some of the many sign-ins and page loads, HTTP 429). */
export default defineConfig({
  testDir: "e2e", timeout: 60_000, expect: { timeout: 20_000 }, workers: 4, fullyParallel: true, reporter: "list",
  use: {
    baseURL: process.env.WEB_URL ?? "http://localhost:3000", trace: "retain-on-failure", actionTimeout: 15_000, contextOptions: { reducedMotion: "reduce" },
    // Microsoft Edge ships with Windows, so no browser download is needed.
    channel: process.env.CI ? undefined : "msedge",
  },
  projects: [{ name: "desktop", use: { ...devices["Desktop Chrome"], channel: "msedge" } }],
});
