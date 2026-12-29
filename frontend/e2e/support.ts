/** E2E yardımcıları: Mailpit (yerel e-posta), operatör aracı, ekran görüntüsü adları. */
import { execFileSync } from "node:child_process"
import { mkdirSync, readFileSync, writeFileSync } from "node:fs"
import { dirname } from "node:path"
import { expect, type Page, type TestInfo } from "@playwright/test"

const MAILPIT = process.env.MAILPIT_URL ?? "http://localhost:8025"
export const AUTH_DIR = "e2e/.auth"
export const OWNER_STATE = `${AUTH_DIR}/owner.json`
/** Kurulumda genel asistana verilen ad (journey): sohbet ve koşu listesi bu adı gösterir. */
export const ASSISTANT_NAME = "Ada"
const RUN_FILE = `${AUTH_DIR}/run.json`

export interface RunInfo {
  email: string
  slug: string
  company: string
}

export function saveRun(run: RunInfo) {
  mkdirSync(AUTH_DIR, { recursive: true })
  writeFileSync(RUN_FILE, JSON.stringify(run, null, 2))
}

export function loadRun(): RunInfo {
  return JSON.parse(readFileSync(RUN_FILE, "utf8")) as RunInfo
}

/** Bu koşuya özgü, tahmin edilemez test değerleri (parola dosyaya/loga yazılmaz). */
export function freshIdentity() {
  const stamp = `${Date.now().toString(36)}${Math.random().toString(36).slice(2, 6)}`
  return {
    email: `e2e-${stamp}@portal.test`,
    password: `E2e-${crypto.randomUUID()}`,
    company: `E2E Deneme ${stamp.toUpperCase()}`,
    stamp,
  }
}

/** Mailpit'te alıcıya gelen son iletideki ilk eşleşen bağlantı; gelene kadar yoklar. */
export async function waitForMailLink(to: string, pattern: RegExp, timeoutMs = 30_000): Promise<string> {
  const deadline = Date.now() + timeoutMs
  while (Date.now() < deadline) {
    const res = await fetch(`${MAILPIT}/api/v1/search?query=${encodeURIComponent(`to:"${to}"`)}&limit=1`)
    const list = (await res.json()) as { messages: { ID: string }[] }
    if (list.messages.length) {
      const msg = (await (await fetch(`${MAILPIT}/api/v1/message/${list.messages[0].ID}`)).json()) as { Text: string }
      const match = msg.Text.match(pattern)
      if (match) return match[0].replace(/&amp;/g, "&")
    }
    await new Promise((r) => setTimeout(r, 1000))
  }
  throw new Error(`Mailpit: ${to} için ileti gelmedi`)
}

export async function mailCount(to: string): Promise<number> {
  const res = await fetch(`${MAILPIT}/api/v1/search?query=${encodeURIComponent(`to:"${to}"`)}`)
  return ((await res.json()) as { messages_count: number }).messages_count
}

/** Operatör onayı — gerçek CLI (docs/04 › make tenant-approve). */
export function approveTenant(slug: string) {
  execFileSync("uv", ["--directory", "../backend", "run", "python", "-m", "apps.ops_api.cli", "approve", slug], {
    stdio: "pipe",
    timeout: 60_000,
  })
}

/** Operatör MCP onayı — gerçek CLI (make mcp-approve, ADR-021). */
export function approveMcp(connectionId: string) {
  execFileSync(
    "uv",
    ["--directory", "../backend", "run", "python", "-m", "apps.ops_api.cli", "mcp-approve", connectionId],
    {
      stdio: "pipe",
      timeout: 90_000,
    }
  )
}

/**
 * Koşunun kiracısını emekliye ayır: etkinse askıya al, bekliyorsa reddet. Askıdaki kiracı
 * `active_tenants` (pilot kapasitesi, global 3) sayısına girmez; aksi halde her koşu bir yer
 * kapar ve iki koşudan sonra onay `capacity_full` ile düşer.
 */
export function retireTenant(slug: string) {
  const cli = (...args: string[]) =>
    execFileSync("uv", ["--directory", "../backend", "run", "python", "-m", "apps.ops_api.cli", ...args], {
      stdio: "pipe",
      timeout: 60_000,
    })
  try {
    cli("suspend", slug, "--reason", "E2E koşusu bitti")
  } catch {
    try {
      cli("reject", slug, "--reason", "E2E koşusu yarıda kaldı")
    } catch {
      // Başvuru hiç oluşmadıysa (ör. kayıt sınırı) temizlenecek kiracı yok
      console.warn(`E2E temizlik: ${slug} için kiracı/başvuru bulunamadı`)
    }
  }
}

/**
 * Yerel koşular hep aynı adresten (geliştirmede 127.0.0.1, konteynerde Docker ağ geçidi): kayıt sınırı (signup_per_hour_per_ip, saatte 5) koşular
 * arasında birikmesin diye sayaç bakım kullanıcısıyla sıfırlanır — sınırın kendisi değişmez
 * (backend canlı testlerindeki giriş sayacı sıfırlamasıyla aynı). Parola konteyner ortamından
 * okunur, ana makinenin komut satırına düşmez.
 */
export function resetSignupBudget() {
  execFileSync(
    "docker",
    [
      "compose",
      "--project-directory",
      "../infra",
      "exec",
      "-T",
      "redis",
      "sh",
      "-c",
      'REDISCLI_AUTH="$REDIS_ADMIN_PASSWORD"; export REDISCLI_AUTH; redis-cli --no-auth-warning --user admin --scan --pattern "rl:signup:*" | xargs -r redis-cli --no-auth-warning --user admin DEL',
    ],
    { stdio: "pipe", timeout: 30_000 }
  )
}

/** ANAYASA §13 bitti tanımı: ekranlar iki boyutta görülür. test-results/ekranlar/<proje>/<ad>.png */
export async function snap(page: Page, info: TestInfo, name: string) {
  const path = `test-results/ekranlar/${info.project.name}/${name}.png`
  mkdirSync(dirname(path), { recursive: true })
  await page.screenshot({ path, fullPage: true })
}

/** Sayfa düzeyinde yatay kaydırma yok (DNA › mobil). */
export async function expectNoHorizontalScroll(page: Page) {
  // Mobil öykünmede taşan içerik yerleşim görünümünü (innerWidth) de büyütür; görsel görünümle karşılaştır.
  const [scroll, width] = await page.evaluate(() => [
    document.documentElement.scrollWidth,
    Math.ceil(window.visualViewport?.width ?? window.innerWidth),
  ])
  if (scroll > width) {
    const widest = await page.evaluate(
      (w) =>
        [...document.querySelectorAll("body *")]
          .filter((e) => e.getBoundingClientRect().right > w + 1)
          .slice(-3)
          .map((e) => `${e.tagName}.${e.className}`.slice(0, 120)),
      width
    )
    throw new Error(`Yatay kaydırma: ${scroll} > ${width}: ${widest.join(" | ")}`)
  }
}

/** Davet edilen kişinin ilk girişi (Keycloak kurulum e-postası → parola → portal). */
export async function signInInvited(page: Page, email: string, password: string, link: string) {
  // Kurulum e-postası (e-posta doğrulama + parola), ardından giriş: Keycloak hangi sayfayı gösterirse o doldurulur
  // (parola belirleme, ad / soyad, önce e-posta sonra parola). Portal açılınca biter.
  await page.goto(link)
  const submit = () => page.locator("input[type=submit], button[type=submit]").first().click()
  const onApp = page.getByRole("button", { name: "Hesap" })
  let loggedInFlow = false
  for (let step = 0; step < 12; step++) {
    await page.waitForLoadState("domcontentloaded")
    if (await onApp.isVisible()) return
    const proceed = page.getByRole("link", { name: /devam|proceed|tıkla/i })
    if (await page.locator("#password-new").isVisible()) {
      await page.locator("#password-new").fill(password)
      await page.locator("#password-confirm").fill(password)
      await submit()
    } else if (await page.locator("#firstName").isVisible()) {
      await page.locator("#firstName").fill("Deneme")
      await page.locator("#lastName").fill("Kullanıcı")
      await submit()
    } else if (await page.locator("#password").isVisible()) {
      await page.locator("#password").fill(password)
      await submit()
    } else if (await page.locator("#username").isVisible()) {
      await page.locator("#username").fill(email)
      await submit()
    } else if (await proceed.count()) {
      await proceed.first().click()
    } else if (!loggedInFlow) {
      loggedInFlow = true
      await page.goto("/welcome")
      await page.getByRole("link", { name: "Giriş yap" }).first().click()
    } else {
      // Keycloak sayfası henüz çizilmedi: bilinen bir alan ya da portal görünene kadar koşullu bekle
      await expect
        .poll(
          async () =>
            (await onApp.isVisible()) ||
            (await page.locator("#password-new, #firstName, #password, #username").first().isVisible()),
          { timeout: 10_000 }
        )
        .toBe(true)
    }
  }
  await expect(onApp).toBeVisible({ timeout: 30_000 })
}

/** Asistanı kaldır (AR, ADR-074): kalıcı silme yalnızca arşivden — süren koşuları iptal edip arşivle, sonra sil.
 * Koşunun hesabı kurum sahibi (journey); sahip değilse arşivde kalır (kiracı zaten askıya alınır). */
export async function removeAssistant(page: Page, id: string) {
  const headers = { "X-Hisar-CSRF": "1" }
  await page.request.post(`/api/assistants/${id}/archive`, { data: { cancel_runs: true }, headers })
  return page.request.delete(`/api/assistants/${id}`, { headers })
}
