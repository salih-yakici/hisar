/**
 * Yol haritası 1.2 kabul ölçütünün ilk yarısı, gerçek yığında:
 * kayıt (Keycloak) → e-posta doğrulama (Mailpit) → kurum başvurusu → operatör onayı (CLI) → giriş → ilk kurulum (IKK).
 * Oturum OWNER_STATE'e yazılır; desktop/mobile projeleri bununla devam eder.
 */
import { rmSync } from "node:fs"
import { expect, test as setup } from "@playwright/test"

import {
  approveTenant,
  ASSISTANT_NAME,
  expectNoHorizontalScroll,
  freshIdentity,
  OWNER_STATE,
  resetSignupBudget,
  saveRun,
  snap,
  waitForMailLink,
} from "./support.ts"

setup("kayıt → doğrulama → başvuru → onay → giriş → ilk kurulum", async ({ page }, info) => {
  setup.setTimeout(120_000) // e-posta, operatör onayı ve kurulumun açılış / kapanış geçişleri
  rmSync("e2e/.auth/run.json", { force: true }) // önceki koşunun kaydı temizliği yanıltmasın
  resetSignupBudget()
  const id = freshIdentity()

  // 1. Portal oturumsuz → karşılama sayfası → "Hesap oluştur" doğrudan Keycloak kayıt formu (Türkçe)
  await page.goto("/")
  await expect(page).toHaveURL(/\/welcome$/)
  await expect(page.getByRole("heading", { level: 1 })).toContainText("kendi sınırlarınızın içinde")
  await expectNoHorizontalScroll(page)
  await snap(page, info, "00-hos-geldin")
  await page.getByRole("link", { name: "Hesap oluştur" }).click()
  await expect(page).toHaveURL(/localhost:8180\/realms\/hisar/)
  await expect(page.locator("html")).toHaveAttribute("lang", "tr")

  // 2. Kayıt formu (e-posta kullanıcı adıdır). Keycloak 26.7: parola formda değil, e-posta doğrulandıktan sonra
  await page.locator("#email").fill(id.email)
  await page.locator("#firstName").fill("Uçtan")
  await page.locator("#lastName").fill("Uca")
  await expect(page.locator("#password")).toHaveCount(0)
  await page.locator("#kc-form-buttons input[type=submit], #kc-form-buttons button[type=submit]").first().click()

  // 3. E-posta doğrulama: bağlantı Mailpit'ten, aynı tarayıcı oturumunda açılır; ardından parola belirlenir
  const link = await waitForMailLink(id.email, /http:\/\/localhost:8180\/realms\/hisar\/login-actions\/action-token\S+/)
  await page.goto(link)
  await page.locator("#password-new").fill(id.password)
  await page.locator("#password-confirm").fill(id.password)
  await snap(page, info, "00b-parola-belirle")
  await page.locator("#kc-submit").click()

  // 4. Kurum başvurusu (kısa ad kurum adından önerilir)
  await expect(page.getByRole("heading", { name: "Kurumunu kaydet" })).toBeVisible()
  await snap(page, info, "01-basvuru-formu")
  await page.getByLabel("Kurum adı").fill(id.company)
  const slug = await page.getByLabel("Kısa ad").inputValue()
  expect(slug).toMatch(/^e2e-deneme-/)
  saveRun({ email: id.email, slug, company: id.company }) // yarıda kalsa da teardown temizler
  await page.getByRole("button", { name: "Başvuruyu gönder" }).click()

  // 5. Bekleme ekranı → operatör onayı
  await expect(page.getByRole("heading", { name: "Başvurun inceleniyor" })).toBeVisible()
  await snap(page, info, "02-bekleme")
  // Operatöre bildirim: kurum, kısa ad, yalnızca alan adı ve konsol bağlantısı (OPS_NOTIFY_EMAIL)
  const opsMail = await waitForMailLink("ops@hisar.local", new RegExp(`Kısa ad: ${slug}[\\s\\S]*ops/applications`))
  expect(opsMail).not.toContain(id.email) // tam adres e-postada değil, konsolda
  approveTenant(slug)

  // 6. Onay sonrası: eski oturum → kendiliğinden yeniden giriş (parola sorulmaz) → portal kilitli, ilk kurulum açılır
  await page.reload()
  await expect(page.getByRole("heading", { level: 1, name: id.company })).toBeVisible({ timeout: 30_000 })
  await expect(page).toHaveURL(/\/setup$/)

  // 7. Kurulum: ad ve kimlik yazılır; üslup, görünüm ve belgeler geçilir. Açılış geçişi kendiliğinden biter
  const step = (name: string) => page.getByRole("heading", { level: 1, name })
  await expect(step("Asistanının adı ne olsun?")).toBeVisible({ timeout: 15_000 })
  await page.getByRole("textbox", { name: "Adı", exact: true }).fill(ASSISTANT_NAME)
  await page
    .getByRole("textbox", { name: "Kimliği ve görevi" })
    .fill(`Sen ${id.company} kurumunun asistanısın, adın ${ASSISTANT_NAME}. Çalışanlara işlerinde yardım edersin.`)
  await expectNoHorizontalScroll(page)
  await snap(page, info, "03-kurulum-kimlik")
  await page.getByRole("button", { name: "Devam" }).click()
  for (const name of ["Nasıl konuşsun?", "Nasıl görünsün?", "Neyi bilsin?"]) {
    await expect(step(name)).toBeVisible()
    await page.getByRole("button", { name: "Şimdilik geç" }).click()
  }
  await expect(step(`${ASSISTANT_NAME} hazır`)).toBeVisible()
  await expectNoHorizontalScroll(page)
  await snap(page, info, "04-kurulum-son-bakis")
  await page.getByRole("button", { name: "Kurulumu bitir" }).click()

  // 8. Kapanış → Sohbet, asistan kendi adıyla karşılar; kilit kalkmıştır: panel açılır
  await expect(page.getByRole("heading", { name: `Merhaba, ben ${ASSISTANT_NAME}` })).toBeVisible({ timeout: 20_000 })
  await expect(page).toHaveURL(/\/chat\?assistant=general$/)
  await page.goto("/")
  await expect(page.getByRole("heading", { name: `Hoş geldin, ${id.company}` })).toBeVisible({ timeout: 30_000 })

  await page.context().storageState({ path: OWNER_STATE })
})
