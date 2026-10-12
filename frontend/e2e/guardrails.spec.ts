/** 1.10.6 kabul ölçütü: KVKK koruma kuralları — aç, kural ekle, metni dene, kaydet; gerçek model çağrısında
 * kişisel veri modele ulaşmaz (maskele), engelle seçilince istek reddedilir. */
import { expect, test } from "@playwright/test"

import { expectNoHorizontalScroll, snap } from "./support.ts"

test("koruma: KVKK paketi + kurum kuralı → önizleme → kaydet → canlı maskeleme ve engel", async ({ page }, info) => {
  test.setTimeout(180_000)

  await page.goto("/koruma")
  await expect(page.getByRole("heading", { name: "Koruma kuralları", level: 1 })).toBeVisible()
  await expect(page.getByRole("heading", { name: "Koruma kapalı" })).toBeVisible()
  await expect(page.getByRole("switch", { name: "T.C. kimlik numarası" })).toBeChecked()
  await expect(page.getByRole("switch", { name: "Araç plakası" })).not.toBeChecked()

  await page.getByRole("switch", { name: "Koruma kuralları" }).click()
  await page.getByLabel("Etiket", { exact: true }).fill("Gizli proje")
  await page.getByLabel("Kelime ya da ifade").fill("Proje Kartal")
  await page.getByRole("button", { name: "Ekle", exact: true }).click()
  await expect(page.getByRole("list", { name: "Kurallar" })).toContainText("Proje Kartal")

  // Metni dene: formdaki (kaydedilmemiş) ayarlarla
  const sample = page.getByLabel("Örnek metin")
  await sample.fill("Proje Kartal için TC 10000000146, tel 0532 123 45 67, müşteri no 12345678902")
  const output = page.getByRole("complementary", { name: "Metni dene" })
  // Sağlaması tutmayan 11 haneli numara (müşteri no) maskelenmez (ADR-025 › 1)
  await expect(output).toContainText(
    "[KEYWORD_REDACTED] için TC [TCKN_REDACTED], tel [TELEFON_REDACTED], müşteri no 12345678902"
  )
  await expectNoHorizontalScroll(page)
  await snap(page, info, "70-koruma")

  await page.getByRole("button", { name: "Kaydet ve uygula" }).click()
  await expect(page.getByText("Koruma kuralları uygulandı.")).toBeVisible()
  await page.reload()
  await expect(page.getByRole("heading", { name: "Koruma açık" })).toBeVisible()
  await expect(page.getByText(/Son uygulama:/)).toBeVisible()

  // Canlı: düz model cevabında kimlik numarası görünmez (LiteLLM içerik filtresi, kiracı takımı)
  const ask = async (text: string) => {
    await page.goto("/playground?mod=model")
    await page.getByLabel("Model", { exact: true }).selectOption("medium")
    const input = page.getByRole("textbox", { name: "Modeli dene" })
    await input.fill(text)
    await input.press("Enter")
  }
  await ask("Şu metni aynen tekrar et: kimlik no 10000000146")
  const answer = page.getByRole("list", { name: "Sohbet" }).locator("li").last()
  await expect(answer).toContainText(/çıktı token/, { timeout: 120_000 })
  await expect(answer).not.toContainText("10000000146")

  // Engelle: istek modele hiç gitmez
  await page.goto("/koruma")
  await page.getByRole("combobox", { name: "T.C. kimlik numarası eylemi" }).selectOption("BLOCK")
  await page.getByRole("button", { name: "Kaydet ve uygula" }).click()
  await expect(page.getByText("Koruma kuralları uygulandı.")).toBeVisible()
  await ask("Kimlik numaram 10000000146")
  await expect(page.getByRole("alert")).toContainText("koruma kuralına takıldı: TC kimlik numarası", {
    timeout: 60_000,
  })

  // Temizlik: başlangıç durumu (masaüstü ve mobil aynı kiracıyı sırayla kullanır); bağ kalkar
  await page.goto("/koruma")
  await page.getByRole("button", { name: "Gizli proje kuralını sil" }).click()
  await page.getByRole("combobox", { name: "T.C. kimlik numarası eylemi" }).selectOption("MASK")
  await page.getByRole("switch", { name: "Koruma kuralları" }).click()
  await page.getByRole("button", { name: "Kaydet ve uygula" }).click()
  await expect(page.getByText("Koruma kuralları kapatıldı.")).toBeVisible()
})
