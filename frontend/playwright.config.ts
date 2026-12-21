import { defineConfig, devices } from '@playwright/test'

/**
 * End-to-end smoke tests. They need the backend running on :8000 with demo data:
 *   cd backend; python -m app.cli demo load; uvicorn app.main:app
 * Then: npx playwright install chromium; npm run test:e2e
 */
export default defineConfig({
  testDir: './tests/e2e',
  use: { baseURL: 'http://localhost:5173', trace: 'on-first-retry' },
  webServer: { command: 'npm run dev', url: 'http://localhost:5173', reuseExistingServer: true },
  projects: [
    { name: 'mobile', use: { ...devices['Pixel 7'] } },
    { name: 'desktop', use: { ...devices['Desktop Chrome'] } },
  ],
})
