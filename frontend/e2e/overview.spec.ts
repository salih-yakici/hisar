import { expect, test } from "@playwright/test"

import { expectNoHorizontalScroll, loadRun, snap } from "./support.ts"

test.describe("Genel bakış", () => {
  test("kurum, kısıtlar, onboarding; klavye ile içeriğe atla", async ({ page }, info) => {
    const run = loadRun()
    await page.goto("/")
    await expect(page.getByRole("heading", { name: "Genel bakış" })).toBeVisible()
    await expect(page.getByText(run.company)).toBeVisible()
    await expect(page.getByText(run.slug, { exact: true })).toBeVisible()
    await expect(page.getByRole("heading", { name: "Başlarken" })).toBeVisible()
    await expect(page.getByRole("heading", { name: "Kısıtlar" })).toBeVisible()
    await expect(page).toHaveTitle("Genel bakış · Hisar")
    await expectNoHorizontalScroll(page)
    if (info.project.name === "mobile") {
      // DNA › Boyutlar: mobilde dokunma hedefi 44px
      const box = await page.getByRole("button", { name: "Kılavuzu gizle" }).boundingBox()
      expect(box?.height).toBeGreaterThanOrEqual(44)
    }
    await snap(page, info, "10-genel-bakis")

    // İlk Tab "İçeriğe atla"; Enter odağı ana içeriğe taşır
    await page.keyboard.press("Tab")
    await expect(page.getByRole("link", { name: "İçeriğe atla" })).toBeFocused()
    await page.keyboard.press("Enter")
    await expect(page.locator("main#icerik")).toBeFocused()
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
