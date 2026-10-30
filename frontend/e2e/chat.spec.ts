/** ADR-037: Sohbet ekranı — genel asistana sor (gerçek model), geçmişte görünür, yeniden açılır; yeni sohbet. */
import { expect, test } from "@playwright/test"

import { expectNoHorizontalScroll, snap } from "./support.ts"

test("sohbet: genel asistan → geçmiş → yeniden aç", async ({ page }, info) => {
  test.setTimeout(150_000) // yerel model yanıtı onlarca saniye sürebilir

  await page.goto("/chat")
  await expect(page).toHaveTitle("Sohbet · Hisar")
  await expect(page.getByLabel("Kiminle konuşuyorsun?")).toHaveValue("general")
  await expect(page.getByText(/Genel asistan yazma, özetleme/)).toBeVisible()
  await expectNoHorizontalScroll(page)
  await snap(page, info, "70-sohbet")

  const input = page.getByRole("textbox", { name: "Mesajın" })
  await input.fill("Tek cümleyle: toplantıyı yarına erteleyen kısa bir mesaj yaz.")
  await input.press("Enter")
  // İlk cevapla konuşma açılır: URL'ye yazılır, 👍/👎 görünür
  await expect(page).toHaveURL(/conversation=[0-9a-f-]{36}/, { timeout: 120_000 })
  await expect(page.getByRole("button", { name: "Beğendim" })).toBeVisible({ timeout: 120_000 })
  const url = page.url()

  // Yeni sohbet → boş ekran; geçmişten eski konuşma yeniden açılır
  await page.getByRole("button", { name: "Yeni sohbet" }).first().click()
  await expect(page).not.toHaveURL(/conversation=/)
  // Masaüstünde geçmiş kenarda; mobilde "Geçmiş" çekmecesinde (en yeni üstte)
  let history = page.getByRole("complementary", { name: "Sohbet geçmişi" })
  if (info.project.name === "mobile") {
    await page.getByRole("button", { name: "Geçmiş" }).click()
    history = page.getByRole("dialog", { name: "Sohbet geçmişi" })
  }
  await history
    .getByRole("button", { name: /toplantıyı yarına erteleyen/ })
    .first()
    .click()
  await expect(page).toHaveURL(url)
  await expect(page.getByRole("dialog")).toBeHidden()
  const chat = page.getByRole("list", { name: "Sohbet" })
  await expect(chat.getByText("Tek cümleyle: toplantıyı yarına erteleyen kısa bir mesaj yaz.")).toBeVisible()
  await expectNoHorizontalScroll(page)
  await snap(page, info, "71-sohbet-gecmis")
})

test("sohbet: dosya ekle → sor → ek çipi geçmişte", async ({ page }, info) => {
  test.setTimeout(150_000)
  await page.goto("/chat")
  await page.locator("input[type=file]").setInputFiles({
    name: "notlar.txt",
    mimeType: "text/plain",
    buffer: Buffer.from("Toplantı kararı: proje 3 Mart'ta başlayacak; sorumlu Ayşe Hanım."),
  })
  await expect(page.getByRole("list", { name: "Eklenen dosyalar" })).toContainText(/notlar\.txt.*karakter/)
  const input = page.getByRole("textbox", { name: "Mesajın" })
  await input.fill("Ekteki nota göre proje hangi gün başlıyor?")
  await input.press("Enter")
  await expect(page).toHaveURL(/conversation=[0-9a-f-]{36}/, { timeout: 120_000 })
  await expect(page.getByRole("button", { name: "Beğendim" })).toBeVisible({ timeout: 120_000 })
  await page.reload()
  await expect(page.getByRole("list", { name: "Ekli dosyalar" })).toContainText("notlar.txt")
  await snap(page, info, "72-sohbet-ek")
})
