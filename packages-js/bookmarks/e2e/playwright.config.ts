import { defineConfig, devices } from '@playwright/test'

// Browserprüfung der gebauten Einzeldatei mit strenger Content-Security-Policy (vorher `npm run build`).
export default defineConfig({
  testDir: '.',
  testMatch: '*.e2e.ts',
  outputDir: '../e2e-results',
  reporter: 'list',
  workers: 1,
  use: { baseURL: 'http://127.0.0.1:5198', locale: 'de-DE', timezoneId: 'Europe/Berlin' },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'] } }],
  webServer: { command: 'node ../demo/server.mjs 5198', url: 'http://127.0.0.1:5198/', reuseExistingServer: false, timeout: 20_000 },
})
