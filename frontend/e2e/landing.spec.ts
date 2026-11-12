/** 1.10.9 kabul ölçütü (ADR-090 tasarımıyla yenilendi): herkese açık karşılama — başlık, katmanlı levha yığını,
 * yol haritasındakiler "Yakında", bölüm bağlantıları, SSS klavyeyle, yatay taşma yok, sayfa her zaman koyu. Oturumsuz. */
import { expect, test } from "@playwright/test"

import { expectNoHorizontalScroll, snap } from "./support.ts"

test.use({ storageState: { cookies: [], origins: [] } })

test("landing: hero, katman yığını, servisler, SSS", async ({ page }, info) => {
  await page.goto("/welcome")
  await expect(page.getByRole("heading", { level: 1 })).toContainText("otonom agent'a")
  const figure = page.getByRole("figure")
  await expect(figure).toHaveAttribute("aria-label", /silikon ve GPU, Model Hub/) // görsel açıklaması
  const services = page.locator("#services li")
  await expect(services.filter({ hasText: "GraphRAG" })).toContainText("Yakında")
  await expect(services.filter({ hasText: "Inference API" })).not.toContainText("Yakında")
  await expect(page.getByRole("main").getByRole("link", { name: "Başla", exact: true }).first()).toHaveAttribute(
    "href",
    /register/
  )
  await expectNoHorizontalScroll(page)

  // İçeriğe atla: ilk Tab
  await page.keyboard.press("Tab")
  await expect(page.getByRole("link", { name: "İçeriğe atla" })).toBeFocused()

  // SSS: klavyeyle açılır
  const faq = page.locator("#faq summary").first()
  await faq.focus()
  await page.keyboard.press("Enter")
  await expect(page.locator("#faq details").first()).toHaveAttribute("open", "")
  await expect(page.locator("#faq").getByText("Türkiye'deki Bulutpark veri merkezinde", { exact: false })).toBeVisible()

  if (info.project.name !== "mobile") {
    await page.getByRole("navigation", { name: "Sayfa" }).getByRole("link", { name: "Güvenlik" }).click()
    await expect(page).toHaveURL(/#security$/)
  }
  await page.evaluate(() => window.scrollTo(0, 0))
  await snap(page, info, "05-landing")
  await page.emulateMedia({ colorScheme: "dark" })
  await expectNoHorizontalScroll(page)
  await snap(page, info, "06-landing-koyu")
})

test("landing: İngilizceye geçiş, yenilemede kalır, giriş sayfası da İngilizce", async ({ page }) => {
  await page.goto("/welcome")
  await page.getByRole("button", { name: "Dil" }).click()
  await page.getByRole("menuitemradio", { name: "English" }).click()
  await expect(page.locator("html")).toHaveAttribute("lang", "en")
  await expect(page.getByRole("heading", { level: 1 })).toContainText("to autonomous agents")
  await expect(page.getByRole("main").getByRole("link", { name: "Get started", exact: true }).first()).toHaveAttribute(
    "href",
    /lang=en/
  )
  await expectNoHorizontalScroll(page)
  await page.reload()
  await expect(page.getByRole("heading", { level: 1 })).toContainText("From silicon")
  await expect(page).toHaveTitle("From silicon to autonomous agents, in Türkiye · Fabreon")
})
