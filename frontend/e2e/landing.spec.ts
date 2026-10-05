/** 1.10.9 kabul ölçütü: herkese açık karşılama — başlık, bölüm bağlantıları, SSS klavyeyle, yatay taşma yok,
 * açık ve koyu tema. Oturumsuz (kayıtlı oturum yüklenmez). */
import { expect, test } from "@playwright/test"

import { expectNoHorizontalScroll, snap } from "./support.ts"

test.use({ storageState: { cookies: [], origins: [] } })

test("landing: hero, surlar, bölümler, SSS, koyu tema", async ({ page }, info) => {
  await page.goto("/hos-geldin")
  await expect(page.getByRole("heading", { level: 1 })).toContainText("verin binadan çıkmadan")
  await expect(page.getByRole("figure")).toContainText("Hisar'ın mimarisi iç içe surlar olarak") // görsel açıklaması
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
  await expect(page.getByText("Türkiye'deki veri merkezimizde", { exact: false })).toBeVisible()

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
  await expect(page.getByRole("heading", { level: 1 })).toContainText("without your data leaving the building")
  await expect(page.getByRole("main").getByRole("link", { name: "Create account" })).toHaveAttribute("href", /lang=en/)
  await expectNoHorizontalScroll(page)
  await page.reload()
  await expect(page.getByRole("heading", { level: 1 })).toContainText("Your AI assistants")
  await expect(page).toHaveTitle("Enterprise AI, without your data leaving the building · Hisar")
})
