import { expect, test } from "@playwright/test"

import { expectNoHorizontalScroll, loadRun, snap } from "./support.ts"

test.describe("Panel", () => {
  test("karşılama, kullanım, servis durumu, kurum, onboarding; klavye ile içeriğe atla", async ({ page }, info) => {
    const run = loadRun()
    await page.goto("/")
    await expect(page.getByRole("heading", { name: `Hoş geldin, ${run.company}` })).toBeVisible()
    await expect(page.getByRole("heading", { name: "Özet" })).toBeVisible()
    await expect(page.getByText("İstek (30 gün)")).toBeVisible() // LiteLLM kullanımı (yönetici)
    await expect(page.getByRole("heading", { name: "Hızlı erişim" })).toBeVisible()
    await expect(page.getByText(run.slug, { exact: true })).toBeVisible()
    // Başlarken üç adım tamamlanınca kendiliğinden gizlenir: koşunun önceki senaryoları (anahtar, koleksiyon,
    // asistan) bitirmiş olabilir. Görünüyorsa kılavuz, görünmüyorsa adımların gerçekten bittiği denetlenir.
    const onboarding = page.getByRole("heading", { name: "Başlarken" })
    await page.waitForLoadState("networkidle") // sayılar yüklenmeden kart "yakında" adımlarıyla görünür
    const guided = await onboarding.isVisible()
    if (!guided) {
      const assistants = (await (await page.request.get("/api/assistants")).json()) as unknown[]
      const keys = (await (await page.request.get("/api/api-keys")).json()) as unknown[]
      expect(assistants.length > 0 && keys.length > 0).toBe(true)
    }
    await expect(page.getByRole("heading", { name: "Kısıtlar" })).toBeVisible()
    await expect(page).toHaveTitle("Panel · Hisar")
    await expectNoHorizontalScroll(page)
    if (guided && info.project.name === "mobile") {
      // DNA › Boyutlar: mobilde dokunma hedefi 44px
      const box = await page.getByRole("button", { name: "Kılavuzu gizle" }).boundingBox()
      expect(box?.height).toBeGreaterThanOrEqual(44)
    }
    await snap(page, info, "10-panel")

    // Analitik: ısı haritası ve dönem seçici
    await page.goto("/analytics") // mobilde kenar çubuğu menü düğmesinin arkasında
    await expect(page.getByRole("heading", { name: "Trend" })).toBeVisible()
    await page.getByRole("tab", { name: "30 gün" }).click()
    await expect(page.getByRole("tab", { name: "30 gün" })).toHaveAttribute("aria-selected", "true")
    await expectNoHorizontalScroll(page)
    await snap(page, info, "12-analytics")
    await page.goto("/")
    await expect(page.getByRole("heading", { name: "Özet" })).toBeVisible() // sayfa yerleşsin

    // İlk Tab "İçeriğe atla"; Enter odağı ana içeriğe taşır
    await page.keyboard.press("Tab")
    await expect(page.getByRole("link", { name: "İçeriğe atla" })).toBeFocused()
    await page.keyboard.press("Enter")
    await expect(page.locator("main#content")).toBeFocused()
  })

  test("yükleniyor ve hata durumları; Tekrar dene kurtarır", async ({ page }, info) => {
    let fail = true
    await page.route("**/api/tenants/me", async (route) => {
      if (fail) {
        await new Promise((r) => setTimeout(r, 400)) // iskelet görünsün
        await route.fulfill({ status: 503, body: "" })
      } else await route.continue()
    })
    await page.goto("/")
    await expect(page.getByRole("status").first()).toBeVisible()
    const alert = page.getByRole("alert").filter({ hasText: "ulaşılamıyor" })
    await expect(alert).toBeVisible()
    await snap(page, info, "11-genel-bakis-hata")

    fail = false
    await alert.getByRole("button", { name: "Tekrar dene" }).click()
    await expect(page.getByRole("heading", { name: "Kısıtlar" })).toBeVisible()
  })
})
