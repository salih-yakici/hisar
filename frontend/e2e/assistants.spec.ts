/** 1.6 + 1.10.4 kabul ölçütü: katalogdan hızlı oluştur; adım adım formla özelleştir → düzenle → sil. */
import { expect, test } from "@playwright/test"

import { expectNoHorizontalScroll, snap } from "./support.ts"

test("asistan: adım adım oluştur (skill + model) → düzenle → kaydet → listede → sil", async ({ page }, info) => {
  const name = `E2E asistan ${info.project.name} ${Date.now().toString(36)}`
  const next = () => page.getByRole("button", { name: "İleri" }).click()

  // Katalog: üç şablon, önizleme rozetiyle
  await page.goto("/asistanlar/katalog")
  await expect(page.getByRole("heading", { name: "Katalog" })).toBeVisible()
  await expect(page.getByText("Önizleme")).toHaveCount(3)
  await expectNoHorizontalScroll(page)
  await snap(page, info, "50-katalog")

  // ① Temel: şablon önceden seçili, Enter bir sonraki adıma geçer
  await page.getByRole("link", { name: "Doküman asistanı şablonunu özelleştirerek oluştur" }).click()
  await expect(page.getByRole("heading", { name: "Yeni asistan", level: 1 })).toBeVisible()
  await expect(page.getByRole("radio", { name: /Doküman asistanı/ })).toHaveAttribute("aria-checked", "true")
  await page.getByLabel("Asistanın adı").fill(name)
  await page.getByLabel("Asistanın adı").press("Enter")
  await expect(page).toHaveURL(/adim=bilgi/)

  // ② Bilgi tabanı boş geçilebilir · ③ Yetenekler: skill ekle
  await next()
  await expect(page).toHaveURL(/adim=yetenek/)
  // Gruplar kapalı başlar: başlığa tıklayınca seçenekler açılır
  await expect(page.getByRole("checkbox", { name: /Kısa ve doğrudan/ })).toBeHidden()
  await page.getByRole("button", { name: /^Skill'ler/ }).click()
  await page.getByRole("checkbox", { name: /Kısa ve doğrudan/ }).check()
  await expect(page.getByRole("complementary", { name: "Özet" })).toContainText("Kısa ve doğrudan")
  await expectNoHorizontalScroll(page)
  await snap(page, info, "51-asistan-yetenek")

  // ④ Davranış: model · ⑤ Koruma · ⑥ Dene → oluştur
  await next()
  await page.getByLabel("Model", { exact: true }).selectOption("medium")
  await expect(page.getByLabel("Talimat (sistem promptu)")).toHaveValue(/Türkçe cevap veren/)
  await next()
  await next()
  await expect(page).toHaveURL(/adim=dene/)
  await page.getByRole("button", { name: "Asistanı oluştur" }).click()
  await expect(page.getByRole("heading", { name, level: 1 })).toBeVisible()
  await expect(page.getByText(`“${name}” oluşturuldu.`)).toBeVisible()
  await page.getByRole("tab", { name: "API ile kullan" }).click()
  await expect(page.getByLabel("model", { exact: true })).toContainText("assistant:e2e-asistan-")

  // Düzenle: kaydedilmemiş değişiklik dene adımında taslakla çalışır
  await page.getByRole("button", { name: "Davranış" }).click()
  await expect(page.getByLabel("Model", { exact: true })).toHaveValue("medium") // oluştururken kaydedildi
  await page.getByLabel("Çıktı biçimi").selectOption("text")
  await expect(page.getByText("Kaydedilmemiş değişiklik var.")).toBeVisible()
  await page.getByRole("button", { name: "Dene ve yayınla" }).click()
  await expect(page.getByText(/Kaydedilmemiş değişiklik var: önizleme/)).toBeVisible()
  await expect(page.getByRole("tab", { name: "Önizleme" })).toHaveAttribute("aria-selected", "true")
  await expect(page.getByText(/kurumunun harcamasına yazılır/)).toBeVisible()
  await expectNoHorizontalScroll(page)
  await snap(page, info, "52-asistan-dene")
  await page.getByRole("button", { name: "Kaydet", exact: true }).click()
  await expect(page.getByText(`“${name}” kaydedildi.`)).toBeVisible()
  await expect(page.getByText("Tüm değişiklikler kayıtlı.")).toBeVisible()

  // Liste
  await page.getByRole("link", { name: "Asistanlar" }).first().click()
  const card = page.locator("main ul > li").filter({ hasText: name }) // bildirimler (sonner) de li
  await expect(card).toContainText("Doküman asistanı")
  await snap(page, info, "53-asistanlar")

  // Sil (kayıt kalıcı mı önce bak)
  await card.getByRole("link", { name }).click()
  await page.getByRole("button", { name: "Yetenekler" }).click()
  await page.getByRole("button", { name: /^Skill'ler 1/ }).click()
  await expect(page.getByRole("checkbox", { name: /Kısa ve doğrudan/ })).toBeChecked()
  await page.getByRole("button", { name: "Sil", exact: true }).click()
  await page.getByRole("alertdialog").getByRole("button", { name: "Asistanı sil" }).click()
  await expect(page).toHaveURL(/\/asistanlar$/)
  await expect(page.locator("main ul > li").filter({ hasText: name })).toHaveCount(0)
})
