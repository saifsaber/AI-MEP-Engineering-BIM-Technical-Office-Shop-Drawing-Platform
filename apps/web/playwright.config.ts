import { defineConfig, devices } from '@playwright/test'

export default defineConfig({
  testDir: './tests',
  use: {
    baseURL: 'http://127.0.0.1:5173',
    trace: 'retain-on-failure',
  },
  webServer: {
    command: 'npm run dev -- --host 127.0.0.1',
    url: 'http://127.0.0.1:5173',
    reuseExistingServer: true,
    env: {
      VITE_API_BASE_URL: process.env.VITE_API_BASE_URL || '',
      VITE_TENANT_ID: process.env.VITE_TENANT_ID || 'tenant-demo',
      VITE_ACTOR_ID: process.env.VITE_ACTOR_ID || 'actor-demo',
    },
  },
  projects: [
    { name: 'desktop-chromium', use: { ...devices['Desktop Chrome'] } },
    { name: 'mobile-chromium', use: { ...devices['Pixel 7'] } },
  ],
})
