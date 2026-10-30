/** Analitik: kümülatif görünüm (kırılım sekmeleri, sağlık ısı haritası) ve seçiciyle asistan görünümü (kalite
 * halkası, ölçüm × memnuniyet grafiği); durum URL'de. */
import { expect, test } from "@playwright/test"

import { expectNoHorizontalScroll, snap } from "./support.ts"

test("analitik: kümülatif → sekmeler → asistan görünümü", async ({ page }, info) => {
  await page.goto("/analytics")
  await expect(page.getByRole("heading", { name: "Trend" })).toBeVisible()
  await page.getByRole("tab", { name: "Haftalık" }).click()
  await expect(page.getByRole("tab", { name: "Haftalık" })).toHaveAttribute("aria-selected", "true")
  await page.getByRole("tab", { name: /API anahtarları/ }).click()
  await expect(page).toHaveURL(/tab=anahtarlar/)
  await expect(page.getByRole("heading", { name: "Asistan sağlığı" })).toBeVisible()
  await expectNoHorizontalScroll(page)
  await snap(page, info, "80-analytics")

  await page.getByLabel("Görünüm").selectOption("general-assistant")
  await expect(page).toHaveURL(/asistan=general-assistant/)
  await expect(page.getByRole("heading", { name: "Kalite skoru" })).toBeVisible()
  await expect(page.getByRole("heading", { name: "Ölçülen kalite ve kullanıcı memnuniyeti" })).toBeVisible()
  await expect(page.getByText(/Yerleşik asistanın değerlendirme seti yok/)).toBeVisible()
  await expectNoHorizontalScroll(page)
  await snap(page, info, "81-analytics-asistan")
  await page.getByRole("button", { name: "Tüm kurum" }).click()
  await expect(page).not.toHaveURL(/asistan=/)
})
