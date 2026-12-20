/// <reference types="node" />

import { defineConfig, devices } from "@playwright/test";

const browserPort = process.env.ADE_BROWSER_PORT;
const isolated = process.env.ADE_ISOLATED_E2E === "1";
const baseURL = "http://localhost:" + (browserPort ?? "3000");

export default defineConfig({
  testDir: "./e2e",
  testIgnore: ["**/voice-stress/**", "**/brand-review/**"],
  fullyParallel: true,
  forbidOnly: !!process.env.CI || isolated,
  retries: process.env.CI ? 2 : 0,
  ...(process.env.CI ? { workers: 1 } : {}),
  reporter: process.env.CI ? [["list"], ["html", { open: "never" }]] : "html",
  tsconfig: "./tsconfig.e2e.json",
  use: {
    baseURL,
    ...(browserPort && !isolated ? { channel: "chrome" } : {}),
    screenshot: browserPort && !isolated ? "on" : "only-on-failure",
    trace: browserPort ? "retain-on-failure" : "on-first-retry",
    video: browserPort ? "off" : "retain-on-failure",
  },
  projects: [
    {
      name: "desktop-chromium",
      use: { ...devices["Desktop Chrome"] },
    },
    {
      name: "mobile-chromium",
      use: { ...devices["Pixel 5"] },
    },
  ],
  webServer: {
    command: "yarn start",
    url: baseURL,
    reuseExistingServer: !process.env.CI && !browserPort,
    timeout: 120_000,
    env: {
      ...(browserPort ? { ADE_FRONTEND_PORT: browserPort } : {}),
      BROWSER: "none",
      VITE_POPCORN_SOCIETY_BACKEND_ADDRESS: "",
      VITE_POPCORN_SOCIETY_CONCIERGE_ADDRESS: "/concierge-api",
      VITE_POPCORN_SOCIETY_OBJECT_STORAGE_ADDRESS:
        "http://localhost:" + (process.env.ADE_STORAGE_PORT ?? "9000"),
    },
  },
});
