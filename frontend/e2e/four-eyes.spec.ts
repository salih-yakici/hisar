/** H12 kabul ölçütü (ADR-052): dört göz — ikinci yönetici davet edilir (gerçek Keycloak + Mailpit), bayrak açılır,
 * yayın "Onaya gönder" olur, isteyen onaylayamaz, ikinci yönetici Onay istekleri'nden onaylar → asistan yayında.
 * Sonda bayrak kapatılır (o da onayla). */
import { expect, test, type Page } from "@playwright/test"

import { expectNoHorizontalScroll, snap, waitForMailLink } from "./support.ts"

const CSRF = { "X-Hisar-CSRF": "1" }

async function signInInvited(page: Page, email: string, password: string, link: string) {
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
      await page.locator("#firstName").fill("İkinci")
      await page.locator("#lastName").fill("Yönetici")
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
      await page.goto("/hos-geldin")
      await page.getByRole("link", { name: "Giriş yap" }).first().click()
    } else {
      await page.waitForTimeout(1_000)
    }
  }
  await expect(onApp).toBeVisible({ timeout: 30_000 })
}

test("dört göz: bayrak → onaya gönder → kendi onaylayamaz → ikinci yönetici onaylar", async ({
  page,
  browser,
}, info) => {
  test.setTimeout(240_000)
  const tag = `${info.project.name}-${Date.now().toString(36)}`
  const second = `e2e-onay-${tag}@portal.test`
  const password = `Onay-${tag}-A1!`
  const invited = await page.request.post("/api/users", { data: { email: second, role: "admin" }, headers: CSRF })
  expect(invited.status()).toBe(201)
  // Davet bağlantısı şimdi alınır: sonraki onay bildirimleri en son ileti olur
  const inviteLink = await waitForMailLink(
    second,
    /http:\/\/localhost:8180\/realms\/hisar\/login-actions\/action-token\S+/
  )

  // 1. Bayrak: Asistanlar › Asistan ayarları › Yayın kuralları › Dört göz
  await page.goto("/asistanlar?sekme=ayarlar")
  await expect(page.getByRole("tab", { name: "Asistan ayarları" })).toHaveAttribute("aria-selected", "true")
  await expectNoHorizontalScroll(page)
  await snap(page, info, "96-asistan-ayarlari")
  await page.getByRole("switch", { name: "Asistan yayını ve üretime alma" }).click()
  await page.getByRole("button", { name: "Kaydet" }).click()
  await expect(page.getByText("Yayın kuralları kaydedildi.")).toBeVisible()

  const other = await browser.newContext({ storageState: { cookies: [], origins: [] } })
  const otherPage = await other.newPage()
  try {
    // 2. Yayın isteği
    const created = await page.request.post("/api/assistants", {
      data: { name: `Dört göz ${tag}`, definition: { model: "strong", tools: [], system_prompt: "Kısa cevap ver." } },
      headers: CSRF,
    })
    const assistant = (await created.json()) as { id: string; name: string }
    await page.goto(`/asistanlar/${assistant.id}?adim=dene`)
    await page.getByRole("button", { name: "Yayınla", exact: true }).click()
    const dialog = page.getByRole("dialog")
    await dialog.getByLabel("Sürüm notu").fill("İlk yayın")
    await dialog.getByRole("button", { name: "Onaya gönder" }).click()
    await expect(page.getByText(/Onaya gönderildi/)).toBeVisible()
    expect(
      (
        (await (await page.request.get(`/api/assistants/${assistant.id}`)).json()) as {
          published_version: number | null
        }
      ).published_version
    ).toBeNull()

    // 3. İsteyen onaylayamaz
    await page.goto("/onaylar")
    const mine = page
      .getByRole("list", { name: "Bekleyen istekler" })
      .getByRole("listitem")
      .filter({ hasText: assistant.name })
    await expect(mine).toContainText("Senin isteğin")
    await expect(mine.getByRole("button", { name: /onayla/i })).toHaveCount(0)
    await expectNoHorizontalScroll(page)
    await snap(page, info, "97-onay-istegi")

    // 4. İkinci yönetici onaylar
    await signInInvited(otherPage, second, password, inviteLink)
    await otherPage.goto("/onaylar")
    const theirs = otherPage
      .getByRole("list", { name: "Bekleyen istekler" })
      .getByRole("listitem")
      .filter({ hasText: assistant.name })
    await expect(theirs).toContainText("system_prompt")
    await theirs.getByRole("button", { name: `${assistant.name} isteğini onayla` }).click()
    await expect(otherPage.getByText("Onaylandı ve uygulandı.")).toBeVisible()
    await snap(otherPage, info, "98-onaylandi")
    await expect
      .poll(
        async () =>
          (
            (await (await page.request.get(`/api/assistants/${assistant.id}`)).json()) as {
              published_version: number | null
            }
          ).published_version
      )
      .toBe(1)
    await page.request.delete(`/api/assistants/${assistant.id}`, { headers: CSRF })
  } finally {
    // Bayrağı kapat (açıkken bu da onaya gider): sahip ister, ikinci yönetici onaylar
    const off = await page.request.put("/api/tenants/me/publish-rules", {
      data: { require_eval: false, min_eval_score: null },
      headers: CSRF,
    })
    if (off.status() === 202) {
      const { change_request } = (await off.json()) as { change_request: { id: string } }
      const r = await otherPage.request.post(`/api/change-requests/${change_request.id}/approve`, { headers: CSRF })
      expect(r.ok()).toBe(true)
    }
    await other.close()
    await page.request.delete(`/api/users/${((await invited.json()) as { id: string }).id}`, { headers: CSRF })
  }
})
