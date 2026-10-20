/** 1.10.9 kabul ölçütü (iş planıyla yenilendi): herkese açık karşılama — başlık, katman sarmalı ve düğmeleri,
 * yol haritasındakiler "Yakında", bölüm bağlantıları, SSS klavyeyle, yatay taşma yok, açık ve koyu tema. Oturumsuz. */
import { expect, test } from "@playwright/test"

import { expectNoHorizontalScroll, snap } from "./support.ts"

test.use({ storageState: { cookies: [], origins: [] } })

test("landing: hero, katman sarmalı, servisler, SSS, koyu tema", async ({ page }, info) => {
  await page.goto("/hos-geldin")
  await expect(page.getByRole("heading", { level: 1 })).toContainText("kendi sınırlarınızın içinde")
  const figure = page.getByRole("figure")
  await expect(figure).toContainText("dönen bir sarmalın basamakları") // görsel açıklaması
  const services = page.locator("#servisler li")
  await expect(services.filter({ hasText: "GraphRAG" })).toContainText("Yakında")
  await expect(services.filter({ hasText: "Inference API" })).not.toContainText("Yakında")
  await expect(page.getByRole("main").getByRole("link", { name: "Hesap oluştur" })).toHaveAttribute("href", /register/)
  await expectNoHorizontalScroll(page)

  // İçeriğe atla: ilk Tab
  await page.keyboard.press("Tab")
  await expect(page.getByRole("link", { name: "İçeriğe atla" })).toBeFocused()

  // SSS: klavyeyle açılır
  const faq = page.locator("#sss summary").first()
  await faq.focus()
  await page.keyboard.press("Enter")
  await expect(page.locator("#sss details").first()).toHaveAttribute("open", "")
  await expect(page.locator("#sss").getByText("Türkiye'deki Bulutpark veri merkezinde", { exact: false })).toBeVisible()

  await figure.getByRole("button", { name: "RAGaaS" }).click()
  await expect(figure.getByRole("button", { name: "RAGaaS" })).toHaveAttribute("aria-pressed", "true")
  await expect(figure).toContainText("her cevap kaynak numarasıyla")
  if (info.project.name !== "mobile") {
    await page.getByRole("navigation", { name: "Sayfa" }).getByRole("link", { name: "Güvenlik" }).click()
    await expect(page).toHaveURL(/#guvenlik$/)
  }
  await page.evaluate(() => window.scrollTo(0, 0))
  await snap(page, info, "05-landing")
  await page.emulateMedia({ colorScheme: "dark" })
  await expectNoHorizontalScroll(page)
  await snap(page, info, "06-landing-koyu")
})

test("landing: İngilizceye geçiş, yenilemede kalır, giriş sayfası da İngilizce", async ({ page }) => {
  await page.goto("/hos-geldin")
  await page.getByRole("button", { name: "Dil" }).click()
  await page.getByRole("menuitemradio", { name: "English" }).click()
  await expect(page.locator("html")).toHaveAttribute("lang", "en")
  await expect(page.getByRole("heading", { level: 1 })).toContainText("within your own borders")
  await expect(page.getByRole("main").getByRole("link", { name: "Create account" })).toHaveAttribute("href", /lang=en/)
  await expectNoHorizontalScroll(page)
  await page.reload()
  await expect(page.getByRole("heading", { level: 1 })).toContainText("AI, within your own borders")
  await expect(page).toHaveTitle("AI, within your own borders · Hisar")
})
