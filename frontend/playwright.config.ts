/**
 * Uçtan uca testler GERÇEK yığına karşı (docs/10 › Test): Keycloak, portal-api, LiteLLM, Mailpit.
 * Önkoşul: `cd infra && make up` (Mailpit dev profili dahil). Sunucular açık değilse başlatılır.
 *
 * setup → bir kez gerçek kayıt yolculuğu (kayıt → e-posta doğrulama → başvuru → onay → giriş),
 *         oturumu e2e/.auth'a yazar. Kayıt IP başına saatte 5 ile sınırlı: koşu başına 1 kayıt.
 * desktop (1440×900) ve mobile (390×844) → aynı oturumla ekranlar ve akışlar.
 * logout → en sonda; oturumu kapatır.
 * cleanup → setup'ın teardown'ı: koşunun kiracısını askıya alır. Yoksa her koşu `active_tenants`
 *           (pilot kapasitesi, 3) yerlerinden birini kalıcı kapar ve üçüncü koşuda onay düşer.
 */
import { defineConfig, devices } from "@playwright/test"

const OWNER_STATE = "e2e/.auth/owner.json"
// Konteyner biçimi (docs/04): E2E_BASE_URL=http://portal.localhost:8088 npm run e2e
// Verilmezse geliştirme biçimi: Vite + host'taki portal-api (gerekirse başlatılır).
const BASE_URL = process.env.E2E_BASE_URL ?? "http://localhost:5173"
const CONTAINER_MODE = !!process.env.E2E_BASE_URL

export default defineConfig({
  testDir: "e2e",
  outputDir: "test-results",
  fullyParallel: false,
  workers: 1, // tek kiracı ve tek oturum paylaşılır
  retries: 0,
  reporter: [["list"], ["html", { open: "never" }]],
  timeout: 60_000,
  expect: { timeout: 10_000 },
  use: {
    baseURL: BASE_URL,
    channel: "chrome", // sistemdeki Chrome; Playwright tarayıcı indirmesi gerekmez
    locale: "tr-TR",
    timezoneId: "Europe/Istanbul",
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
  },
  projects: [
    {
      name: "setup",
      testMatch: /journey\.setup\.ts/,
      teardown: "cleanup",
      use: { viewport: { width: 1440, height: 900 } },
    },
    { name: "cleanup", testMatch: /cleanup\.teardown\.ts/ },
    {
      name: "desktop",
      testMatch: /.*\.spec\.ts/,
      testIgnore: /logout\.spec\.ts/,
      dependencies: ["setup"],
      use: { viewport: { width: 1440, height: 900 }, storageState: OWNER_STATE },
    },
    {
      name: "mobile",
      testMatch: /.*\.spec\.ts/,
      testIgnore: /logout\.spec\.ts/,
      dependencies: ["setup"],
      use: {
        ...devices["Pixel 7"],
        viewport: { width: 390, height: 844 },
        storageState: OWNER_STATE,
        channel: "chrome",
      },
    },
    {
      name: "logout",
      testMatch: /logout\.spec\.ts/,
      dependencies: ["desktop", "mobile"],
      use: { viewport: { width: 1440, height: 900 }, storageState: OWNER_STATE },
    },
  ],
  webServer: CONTAINER_MODE
    ? []
    : [
        {
          command: "uv --directory ../backend run uvicorn apps.portal_api.main:app --port 8100",
          url: "http://127.0.0.1:8100/health",
          reuseExistingServer: true,
          timeout: 60_000,
        },
        { command: "npm run dev", url: "http://localhost:5173", reuseExistingServer: true, timeout: 60_000 },
      ],
})
