import { defineConfig } from "@playwright/test";
export default defineConfig({
  timeout: 120000,
  use: {
    actionTimeout: 10000,
    baseURL: "http://127.0.0.1:8012",
    launchOptions: {
      executablePath: process.env.CHROMIUM || "/usr/bin/chromium",
      args: ["--no-sandbox"],
    },
    viewport: { width: 1440, height: 1000 },
  },
});
