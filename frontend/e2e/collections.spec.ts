/** 1.3 kabul ölçütü: durum `ready` oluyor — gerçek yığında (nesne deposu, DBOS işçisi, LiteLLM gömme). M2: API erişimi
 * anahtarı ve "Arama dene" kurumun anahtarıyla. */
import { expect, test } from "@playwright/test"

import { expectNoHorizontalScroll, snap } from "./support.ts"
import { scannedPdfBytes, zipBombDocx } from "./fixtures.ts"

const TXT =
  "MADDE 7 Yıllık İzin\nÇalışan bir yıllık kıdemden sonra on dört gün izin kullanır.\n\n" +
  "MADDE 8 Fazla Mesai\nHaftalık kırk beş saati aşan çalışma yüzde elli zamlı ödenir.\n"

test("collection: oluştur → yükle → ready / sebepli failed → yeni sürüm → sil", async ({ page }, info) => {
  test.setTimeout(360_000) // asistan adımı yerel modelde dakikaya yakın sürebilir
  const name = `E2E ${info.project.name} ${Date.now().toString(36)}`

  await page.goto("/collections")
  await page
    .getByRole("button", { name: /koleksiyon(unu)? oluştur/i })
    .first()
    .click()
  await page.getByLabel("Ad").fill(name)
  await page.getByLabel("Erişim grupları").fill("IK") // tr-TR'de "ık" olmamalı
  // Genel RAG API'si (M2): anahtar varsayılan kapalı; gruplu koleksiyonda API'de görünmeyeceği söylenir
  const apiSwitch = page.getByRole("switch", { name: "API erişimi" })
  await expect(apiSwitch).not.toBeChecked()
  await apiSwitch.click()
  await expect(apiSwitch).toBeChecked()
  await expect(page.getByText("Erişim grubu olan koleksiyon API'de görünmez", { exact: false })).toBeVisible()
  await snap(page, info, "39-koleksiyon-api-erisimi")
  await apiSwitch.click() // bu senaryo API'siz sürer
  await page.getByRole("dialog").getByRole("button", { name: "Koleksiyon oluştur" }).click()
  await expect(page.getByRole("heading", { name })).toBeVisible() // doğrudan detaya geçti
  await expect(page.getByText("ik", { exact: true }).first()).toBeVisible()

  const input = page.locator('input[type="file"]')
  await input.setInputFiles([
    { name: "izin.txt", mimeType: "text/plain", buffer: Buffer.from(TXT) },
    { name: "tarama.pdf", mimeType: "application/pdf", buffer: scannedPdfBytes() },
    { name: "kurulum.exe", mimeType: "application/octet-stream", buffer: Buffer.from("MZ") },
  ])
  await expect(page.getByText("Bu dosya türü desteklenmiyor", { exact: false })).toBeVisible() // istemcide

  const row = (file: string) => page.locator("li, tr").filter({ hasText: file }).filter({ visible: true }).first()
  await expect(row("izin.txt")).toContainText("Hazır", { timeout: 60_000 })
  await expect(row("tarama.pdf")).toContainText("Taranmış PDF", { timeout: 60_000 })
  await expectNoHorizontalScroll(page)
  await snap(page, info, "40-koleksiyon-detay")

  // Zip bombası: sunucu açmadan reddeder (413 archive_too_large), liste değişmez
  const bomb = zipBombDocx()
  expect(bomb.length).toBeLessThan(1024 * 1024)
  await input.setInputFiles([{ name: "bomba.docx", mimeType: "application/octet-stream", buffer: bomb }])
  await expect(page.getByText("Dosya açıldığında çok büyük", { exact: false })).toBeVisible()
  await expect(page.locator("li, tr").filter({ hasText: "bomba.docx" }).filter({ hasText: "Hazır" })).toHaveCount(0)

  // Aynı ad → yeni sürüm
  await input.setInputFiles([
    { name: "izin.txt", mimeType: "text/plain", buffer: Buffer.from(TXT + "\nMADDE 9 Ek\nYeni madde.\n") },
  ])
  await expect(page.getByText("Yeni sürüm yüklendi.")).toBeVisible()
  await expect(row("izin.txt")).toContainText("Hazır", { timeout: 60_000 })

  // Doküman sil
  await row("tarama.pdf").getByRole("button", { name: "tarama.pdf dokümanını sil" }).click()
  await page.getByRole("alertdialog").getByRole("button", { name: "Dokümanı sil" }).click()
  await expect(page.getByText("“tarama.pdf” silindi.")).toBeVisible()
  await expect(page.locator("li, tr").filter({ hasText: "tarama.pdf" }).filter({ visible: true })).toHaveCount(0)
  await expect(page.getByText("1 / 1 doküman hazır")).toBeVisible()

  // Arama dene (1.4): klavyeyle sor, doğru madde kaynağıyla ilk sırada
  await page.getByRole("tab", { name: "Arama dene" }).click()
  await page.getByLabel("Bir soru sor").fill("haftalık saati aşarsam zamlı mı ödenir")
  await page.getByLabel("Bir soru sor").press("Enter")
  await expect(page.getByText(/parça bulundu/)).toBeVisible({ timeout: 30_000 })
  const first = page.getByRole("region", { name: "Arama dene" }).getByRole("listitem").first()
  await expect(first).toContainText("izin.txt")
  await expect(first).toContainText("MADDE 8 Fazla Mesai")
  await expect(first.locator("mark").first()).toBeVisible() // eşleşen kelime vurgulu
  await expectNoHorizontalScroll(page)
  await snap(page, info, "42-arama-dene")

  // Asistana sor (1.5): gerçek ajan + yerel model. Model metni değişken; adım ve kaynak bağı sabittir.
  await page.getByRole("tab", { name: "Asistana sor" }).click()
  const chatInput = page.getByPlaceholder(/Sorunu yaz/)
  await chatInput.fill("Fazla mesai ücreti nasıl ödenir?")
  await chatInput.press("Enter")
  await expect(page.getByText("Asistan dokümanlarda arıyor…")).toBeVisible()
  const reply = page.getByRole("region", { name: "Asistana sor" }).getByText("Doküman asistanı", { exact: true })
  await expect(reply).toBeVisible({ timeout: 240_000 })
  // Ad, cevap akarken görünür; adım özeti cevap bitince gelir (yerel modelde akış dakikayı bulabilir)
  const steps = page.getByRole("button", { name: /^\d+ adım/ })
  await expect(steps).toBeVisible({ timeout: 240_000 })
  await steps.click()
  await expect(page.getByRole("list", { name: "Adımlar" }).getByText("Doküman aradı").first()).toBeVisible()
  await expectNoHorizontalScroll(page)
  await snap(page, info, "43-asistana-sor")

  // Liste kartı
  await page.getByRole("link", { name: "Koleksiyonlar" }).first().click()
  await expect(page.getByRole("link", { name: new RegExp(name) })).toBeVisible()
  await snap(page, info, "41-koleksiyonlar")

  // Koleksiyonu sil
  await page.getByRole("link", { name: new RegExp(name) }).click()
  await page.getByRole("button", { name: "Sil", exact: true }).click()
  await page.getByRole("alertdialog").getByRole("button", { name: "Koleksiyonu sil" }).click()
  await expect(page).toHaveURL(/\/collections$/)
  await expect(page.getByRole("link", { name: new RegExp(name) })).toHaveCount(0)
})
