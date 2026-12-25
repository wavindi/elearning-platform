import { defineConfig, devices } from '@playwright/test';

const port = process.env.E2E_PORT ?? '8923';
const origin = `http://127.0.0.1:${port}`;

export default defineConfig({
  testDir: './tests',
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 1 : 0,
  workers: 1, // the demo accounts share one database
  reporter: process.env.CI ? [['list'], ['html', { open: 'never' }]] : 'list',
  use: {
    baseURL: `${origin}/elearning/`,
    locale: 'en-GB',
    actionTimeout: 5_000,
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
  },
  projects: [
    { name: 'desktop', use: { ...devices['Desktop Chrome'] }, testIgnore: /mobile/ },
    { name: 'mobile', use: { ...devices['Pixel 7'] }, testMatch: /mobile/ },
  ],
  webServer: {
    command: `${process.env.PYTHON ?? 'python'} serve.py`,
    url: `${origin}/elearning/api/health`,
    reuseExistingServer: false,
    timeout: 60_000,
  },
});
