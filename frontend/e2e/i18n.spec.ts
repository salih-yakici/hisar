/** Çoklu dil (ADR-023): kabuktaki dil seçici bütün paneli çevirir; tarih/sayı biçimi de dile uyar. */
import { expect, test } from "@playwright/test"

import { expectNoHorizontalScroll, loadRun, snap } from "./support.ts"

test("dil: panel İngilizceye geçer, gezinme ve sayfalar çevrilir, Türkçeye döner", async ({ page }, info) => {
  const run = loadRun()
  await page.goto("/")
  await page.getByRole("button", { name: "Dil" }).click()
  await page.getByRole("menuitemradio", { name: "English" }).click()
  await expect(page.getByRole("heading", { name: `Welcome, ${run.company}` })).toBeVisible()
  await expect(page.getByRole("heading", { name: "Service status" })).toBeVisible()
  await expect(page).toHaveTitle("Overview · Hisar")
  await expectNoHorizontalScroll(page)
  await snap(page, info, "90-panel-en")

  await page.goto("/koleksiyonlar")
  await expect(page.getByRole("heading", { level: 1, name: "Collections" })).toBeVisible()
  await page.goto("/anahtarlar")
  await expect(page.getByRole("heading", { level: 1, name: "API keys" })).toBeVisible()
  await expect(page.getByRole("heading", { name: "Quick start" })).toBeVisible()

  await page.getByRole("button", { name: "Language" }).click()
  await page.getByRole("menuitemradio", { name: "Türkçe" }).click()
  await expect(page.getByRole("heading", { level: 1, name: "API anahtarları" })).toBeVisible()
  await expect(page.locator("html")).toHaveAttribute("lang", "tr")
})
