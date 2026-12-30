import { defineConfig } from '@playwright/test';

export default defineConfig({
  testDir: './smoke',
  timeout: 60000,
  workers: 1,
  retries: 0,
  reporter: [['list'], ['json', { outputFile: '../artifacts/integration/browser.json' }]],
  use: {
    baseURL: 'http://127.0.0.1:3010',
    channel: process.env.BIKEFLOW_BROWSER_CHANNEL || undefined,
    screenshot: 'only-on-failure',
    viewport: { width: 1440, height: 960 },
  },
});
