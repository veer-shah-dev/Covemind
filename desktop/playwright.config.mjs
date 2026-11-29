// End-to-end tests for the Covemind desktop app (Electron + Python backend + mock local AI).
// Run: npm run test:e2e   (builds the UI first; needs the Python environment with the backend deps)
import { defineConfig } from '@playwright/test'

export default defineConfig({
  testDir: './e2e',
  // One app at a time: the backend always uses port 7799.
  workers: 1,
  fullyParallel: false,
  timeout: 180_000,
  expect: { timeout: 30_000 },
  retries: process.env.CI ? 1 : 0,
  reporter: [['list'], ['html', { open: 'never', outputFolder: 'e2e/report' }]],
  outputDir: 'e2e/results',
})
