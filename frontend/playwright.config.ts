import { defineConfig, devices } from '@playwright/test';

export default defineConfig({
  testDir: './e2e',
  fullyParallel: false,
  workers: 1,
  retries: 0,
  use: {
    baseURL: 'http://127.0.0.1:3000',
    trace: 'off',
    screenshot: 'off',
    permissions: ['clipboard-read', 'clipboard-write'],
  },
  webServer: [
    {
      command:
        // fresh run cache each session: cached payloads freeze persona shapes
        // (e.g. pre-terrain cards) and would replay stale rosters
        'rm -f data-e2e/run_cache.sqlite && ' +
        'PYTHONPATH=backend FIXTURE_MODE=1 ' +
        'DB_PATH=data-e2e/rehearsal.db CACHE_DB_PATH=data-e2e/run_cache.sqlite ' +
        'SHARE_CARDS_DIR=data-e2e/share_cards ' +
        '.venv/bin/python -m uvicorn main:app --host 127.0.0.1 --port 8010',
      cwd: '..',
      url: 'http://127.0.0.1:8010/health',
      reuseExistingServer: false,
      timeout: 120_000,
    },
    {
      command: 'BACKEND_URL=http://127.0.0.1:8010 npm run dev',
      url: 'http://127.0.0.1:3000',
      reuseExistingServer: false,
      timeout: 120_000,
    },
  ],
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'] } }],
});
