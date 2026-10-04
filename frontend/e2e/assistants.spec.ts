/** 1.6 kabul ölçütü: müşteri kendi asistanını kuruyor — katalog → üç tık → düzenle → kaydet → sil. */
import { expect, test } from "@playwright/test"

import { expectNoHorizontalScroll, snap } from "./support.ts"

test("asistan: katalogdan oluştur → taslak ayarı → kaydet → listede → sil", async ({ page }, info) => {
  const name = `E2E asistan ${info.project.name} ${Date.now().toString(36)}`

  // Katalog: üç şablon, önizleme rozetiyle
  await page.goto("/asistanlar/katalog")
  await expect(page.getByRole("heading", { name: "Katalog" })).toBeVisible()
  await expect(page.getByText("Önizleme")).toHaveCount(3)
  await expectNoHorizontalScroll(page)
  await snap(page, info, "50-katalog")

  // Üç tık: Kullan → ad → oluştur (koleksiyon bağlamadan da olur)
  await page.getByRole("button", { name: "Doküman asistanı şablonunu kullan" }).click()
  const dialog = page.getByRole("dialog")
  await dialog.getByLabel("Asistanın adı").fill(name)
  await dialog.getByRole("button", { name: "Asistanı oluştur" }).click()
  await expect(page.getByRole("heading", { name, level: 1 })).toBeVisible()
  await expect(page.getByText(`“${name}” oluşturuldu.`)).toBeVisible()
  await expect(page.getByText("Özel asistan")).toBeVisible()
  await expect(page.getByLabel("model", { exact: true })).toContainText("assistant:e2e-asistan-")

  // Kaydedilmemiş değişiklik: dene paneli taslakla çalışır
  await page.getByLabel("Model", { exact: true }).selectOption("medium")
  await expect(page.getByText("Kaydedilmemiş ayarlarla deniyorsun.")).toBeVisible()
  await page.getByRole("button", { name: "Talimatı düzenle" }).click()
  await expect(page.getByLabel("Talimat (sistem promptu)")).toHaveValue(/Türkçe cevap veren/)
  await expectNoHorizontalScroll(page)
  await snap(page, info, "51-asistan-duzenle")
  await page.getByRole("button", { name: "Kaydet" }).click()
  await expect(page.getByText(`“${name}” kaydedildi.`)).toBeVisible()
  await expect(page.getByText("Tüm değişiklikler kayıtlı.")).toBeVisible()

  // Liste
  await page.getByRole("link", { name: "Asistanlar" }).first().click()
  const card = page.locator("main ul > li").filter({ hasText: name }) // bildirimler (sonner) de li
  await expect(card).toContainText("Doküman asistanı")
  await snap(page, info, "52-asistanlar")

  // Sil
  await card.getByRole("link", { name }).click()
  await expect(page.getByLabel("Model", { exact: true })).toHaveValue("medium") // kayıt kalıcı
  await page.getByRole("button", { name: "Sil", exact: true }).click()
  await page.getByRole("alertdialog").getByRole("button", { name: "Asistanı sil" }).click()
  await expect(page).toHaveURL(/\/asistanlar$/)
  await expect(page.locator("main ul > li").filter({ hasText: name })).toHaveCount(0)
})
