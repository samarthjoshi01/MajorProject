import { defineConfig, devices } from "@playwright/test";

/**
 * End-to-end tests against the real Studio backend serving the production build.
 * The backend needs the restored Phase 1-4 data root (CQDP_DATA_ROOT) and, for the
 * live journeys, the installed Qwen2.5-0.5B engineering model. Live tests use the
 * Studio cache, so repeated runs do not regenerate identical requests.
 */
const port = Number(process.env.CQDP_E2E_PORT ?? 8000);
const baseURL = process.env.CQDP_E2E_BASE_URL ?? `http://127.0.0.1:${port}`;

export default defineConfig({
  testDir: "./e2e",
  timeout: 240_000,
  expect: { timeout: 20_000 },
  fullyParallel: false,
  workers: 1,
  retries: 0,
  reporter: [["list"]],
  use: { baseURL, trace: "off", screenshot: "off" },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"], viewport: { width: 1440, height: 900 } } }],
  webServer: process.env.CQDP_E2E_BASE_URL
    ? undefined
    : {
        command: `uv run --extra studio cqdp studio serve --port ${port}`,
        cwd: "..",
        url: `${baseURL}/api/health`,
        reuseExistingServer: true,
        timeout: 180_000,
      },
});
