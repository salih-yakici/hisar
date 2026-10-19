/** ADR-024 kabul ölçütü: asistanda soru setini Excel/CSV'den yükle → satır denetimi → kaydet → değerlendirmeyi
 * koş (gerçek ajan + yargıç) → rapor. Kurumun koleksiyonu yok: "cevabı yok" sorusu asistanın sabit
 * cevabıyla deterministik geçer; yargıç kararı modele bağlı olduğundan yalnızca koşunun bittiği denetlenir. */
import { expect, test } from "@playwright/test"

import { expectNoHorizontalScroll, snap } from "./support.ts"

test("değerlendirme: set içe aktar → kaydet → koş → rapor", async ({ page }, info) => {
  test.setTimeout(240_000)
  const name = `E2E değerlendirme ${info.project.name} ${Date.now().toString(36)}`
  await page.goto("/asistanlar/katalog")
  await page
    .getByRole("list", { name: "Şablonlar" })
    .getByRole("button", { name: /Doküman asistanı/ })
    .click()
  await page.getByRole("button", { name: "Doküman asistanı şablonunu kullan" }).click()
  await page.getByLabel("Asistanın adı").fill(name)
  await page.getByRole("button", { name: "Asistanı oluştur" }).click()
  await expect(page.getByRole("heading", { name, level: 1 })).toBeVisible()

  await page.goto(`${page.url().split("?")[0]}?adim=dene`)
  await page.getByRole("tab", { name: "Değerlendir" }).click()
  await page.getByRole("tab", { name: /Soru seti/ }).click()
  // Soru önerisi: kurumun hazır dokümanı yok → nedenini söyler (öneri üretimi canlıda ayrıca denendi)
  await page.getByRole("button", { name: "Dokümanlardan soru öner" }).click()
  await expect(page.getByText("Asistanın bağlı koleksiyonlarında hazır doküman yok.", { exact: false })).toBeVisible()
  const csv = "Soru;Beklenen cevap;Cevabı yok\nDoğum izni kaç hafta?;;evet\nEksik satır;;\n"
  await page.locator('input[type="file"][accept=".xlsx,.csv"]').setInputFiles({
    name: "set.csv",
    mimeType: "text/csv",
    buffer: Buffer.from("﻿" + csv, "utf-8"),
  })
  await expect(page.getByText("2 soru eklendi; gözden geçirip kaydet.")).toBeVisible()
  // Satır denetimi: ikinci satırda beklenen yok → kaydet kapalı, satırın yanında ileti
  await expect(page.getByText("Beklenen cevap, olmazsa olmaz ifade ya da ajan beklentisi gerekli.")).toBeVisible()
  await expect(page.getByRole("button", { name: "Soru setini kaydet" })).toBeDisabled()
  await page.getByRole("button", { name: "2. soruyu sil" }).click()
  await page.getByRole("button", { name: "Soru setini kaydet" }).click()
  await expect(page.getByText("Soru seti kaydedildi (1 soru).")).toBeVisible()
  await expectNoHorizontalScroll(page)
  await snap(page, info, "55-degerlendirme-set")

  await page.getByRole("button", { name: "Değerlendirmeyi başlat" }).click()
  await expect(page.getByRole("tab", { name: "Sonuçlar" })).toHaveAttribute("aria-selected", "true")
  await expect(page.getByText("Bitti")).toBeVisible({ timeout: 200_000 })
  const row = page.getByRole("list", { name: "Sonuçlar" }).getByRole("listitem").first()
  await expect(row).toContainText("Doğum izni kaç hafta?")
  await row.locator("summary").click()
  await expect(row.getByText("Asistanın cevabı")).toBeVisible()
  await expect(row.getByRole("list", { name: "Kesin kontroller" })).toContainText("Bulunamadı dedi")
  await expectNoHorizontalScroll(page)
  await snap(page, info, "56-degerlendirme-rapor")

  // Geçmiş + temizlik
  await page.getByRole("tab", { name: "Geçmiş" }).click()
  await expect(page.getByRole("list", { name: "Geçmiş" }).getByRole("listitem")).toHaveCount(1)
  await page.getByRole("button", { name: "Arşivle" }).click()
  await page.getByRole("alertdialog").getByRole("button", { name: "Arşivle" }).click()
  await page.getByRole("button", { name: "Kalıcı sil" }).click()
  await page.getByRole("alertdialog").getByRole("button", { name: "Kalıcı olarak sil" }).click()
  await expect(page).toHaveURL(/\/asistanlar$/)
})
