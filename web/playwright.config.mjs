import { defineConfig, devices } from "@playwright/test";

export default defineConfig({
  testDir: "./tests",
  testMatch: "*.spec.mjs",
  use: {
    baseURL: "http://127.0.0.1:4178",
    serviceWorkers: "block",
    launchOptions: { executablePath: process.env.ESTOA_TEST_CHROMIUM },
  },
  projects: [
    { name: "iPhone 13 (Chromium emulation)", use: { ...devices["iPhone 13"], browserName: "chromium" } },
    { name: "Pixel 7 (Chromium emulation)", use: { ...devices["Pixel 7"] } },
  ],
  webServer: {
    command: "node node_modules/vite/bin/vite.js --host 127.0.0.1 --port 4178 --strictPort",
    url: "http://127.0.0.1:4178",
    env: {
      VITE_COMMERCIAL_PREVIEW: "true",
      VITE_ACCOUNTS_PREVIEW: "true",
      VITE_EMAIL_PREVIEW: "true",
      VITE_PAYMENT_PREVIEW: "true",
      VITE_ACCOUNTS_API: "https://account-preview.example.test",
    },
  },
});
