/**
 * ADR-037, GSA: Sohbet ekranı — genel asistana sor (gerçek model), geçmişte görünür, yeniden açılır; yeni sohbet.
 * GSA düzeni: geçmiş paneli kapalı başlar ("Geçmiş" düğmesi; mobilde çekmece), ek "+" menüsünden. "Kiminle" seçimi
 * yazma kutusunun altındaki satırda (GDS).
 */
import { expect, test, type Locator } from "@playwright/test"

import { ASSISTANT_NAME, expectNoHorizontalScroll, snap } from "./support.ts"

test("sohbet: genel asistan → geçmiş → yeniden aç", async ({ page }, info) => {
  test.setTimeout(150_000) // yerel model yanıtı onlarca saniye sürebilir
  const mobile = info.project.name === "mobile"

  await page.goto("/chat")
  await expect(page).toHaveTitle("Sohbet · Hisar")
  await expect(page.getByRole("heading", { name: `Merhaba, ben ${ASSISTANT_NAME}` })).toBeVisible()
  await expect(page.getByRole("button", { name: "Kiminle konuşacağını seç" })).toContainText(ASSISTANT_NAME)
  // SBN Kabul 4: genel asistanda tanıtım cümlesi yok (belgeli ve belgesiz iki eski metin de)
  await expect(page.getByText(/Genel asistan yazma, özetleme/)).toHaveCount(0)
  await expect(page.getByText(/erişebildiklerinde de arar|Kurumunun dokümanlarına erişmez/)).toHaveCount(0)
  // Geçmiş paneli kapalı başlar
  await expect(page.getByRole("complementary", { name: "Sohbet geçmişi" })).toHaveCount(0)
  if (!mobile) {
    await expect(page.getByRole("button", { name: "Geçmiş", exact: true })).toHaveAttribute("aria-expanded", "false")
  }
  await expectNoHorizontalScroll(page)
  await snap(page, info, "70-sohbet")

  const input = page.getByRole("textbox", { name: "Mesajın" })
  await input.fill("Tek cümleyle: toplantıyı yarına erteleyen kısa bir mesaj yaz.")
  await input.press("Enter")
  // İlk cevapla konuşma açılır: URL'ye yazılır, 👍/👎 görünür
  await expect(page).toHaveURL(/conversation=[0-9a-f-]{36}/, { timeout: 120_000 })
  await expect(page.getByRole("button", { name: "Beğendim" })).toBeVisible({ timeout: 120_000 })
  const url = page.url()

  // Yeni sohbet → boş ekran; geçmişten eski konuşma yeniden açılır (en yeni üstte).
  // Masaüstünde "Geçmiş" kenar panelini açar, "Yeni sohbet" panelde; mobilde başlıkta "+" ve çekmece.
  let history: Locator
  if (mobile) {
    await page.getByRole("button", { name: "Yeni sohbet" }).click()
    await expect(page).not.toHaveURL(/conversation=/)
    await page.getByRole("button", { name: "Geçmişi aç" }).click()
    history = page.getByRole("dialog", { name: "Sohbetler" })
  } else {
    await page.getByRole("button", { name: "Geçmiş", exact: true }).click()
    history = page.getByRole("complementary", { name: "Sohbet geçmişi" })
    await expect(history).toBeVisible()
    await expect(page.getByRole("button", { name: "Geçmişi kapat" })).toHaveAttribute("aria-expanded", "true")
    await history.getByRole("button", { name: "Yeni sohbet" }).click()
    await expect(page).not.toHaveURL(/conversation=/)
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
  // Ek "+" menüsünden; satır adı genel sohbet resim alıyorsa "Dosya veya resim ekle", yoksa "Dosya ekle"
  await page.getByRole("button", { name: "Ekle", exact: true }).click()
  const [chooser] = await Promise.all([
    page.waitForEvent("filechooser"),
    page.getByRole("menuitem", { name: /^Dosya (veya resim )?ekle/ }).click(),
  ])
  await chooser.setFiles({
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
