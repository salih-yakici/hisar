/** 1.10.5 kabul ölçütü: playground — asistan yoksa düz model; gerçek model çağrısı, ölçü satırı, "Kodu al". */
import { expect, test } from "@playwright/test"

import { expectNoHorizontalScroll, snap } from "./support.ts"

test("playground: düz modelle sohbet → süre/token → kod örneği", async ({ page }, info) => {
  test.setTimeout(150_000) // yerel model yanıtı onlarca saniye sürebilir

  await page.goto("/playground")
  await expect(page.getByRole("heading", { name: "Playground", level: 1 })).toBeVisible()
  // Yeni kiracının asistanı yok: boş durum düz modele yönlendirir
  await expect(page.getByText("Henüz bir asistanın yok.", { exact: false })).toBeVisible()
  await page.getByRole("button", { name: "Düz modeli dene" }).click()
  await expect(page).toHaveURL(/mod=model/)
  await expect(page.getByRole("button", { name: "Düz model" })).toHaveAttribute("aria-pressed", "true")

  await page.getByLabel("Model", { exact: true }).selectOption("medium")
  await page.getByLabel("Talimat (isteğe bağlı)").fill("Tek cümleyle, Türkçe cevap ver.")
  await expectNoHorizontalScroll(page)
  await snap(page, info, "60-playground")

  const input = page.getByRole("textbox", { name: "Modeli dene" })
  await input.fill("Merhaba, bugün nasılsın?")
  await input.press("Enter")
  await expect(page.getByText("Model yazıyor…")).toBeVisible()
  const answer = page.getByRole("list", { name: "Sohbet" }).getByText(/çıktı token/)
  await expect(answer).toBeVisible({ timeout: 120_000 })
  await expectNoHorizontalScroll(page)
  await snap(page, info, "61-playground-cevap")

  // Kodu al: o anki ayarlar örneğe girer
  await page.getByRole("button", { name: "Kodu al" }).click()
  const dialog = page.getByRole("dialog", { name: "Uygulamandan çağır" })
  await expect(dialog.locator("pre[aria-label=Terminal]")).toContainText('"model": "medium"')
  await expect(dialog.locator("pre[aria-label=Terminal]")).toContainText("Tek cümleyle")
  await dialog.getByRole("tab", { name: "Python" }).click()
  await expect(dialog.locator("pre[aria-label=Python]")).toContainText('model="medium"')
  await snap(page, info, "62-playground-kod")
  await page.keyboard.press("Escape")
  await expect(dialog).toBeHidden()
})
