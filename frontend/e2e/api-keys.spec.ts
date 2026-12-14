/** 1.2 kabul ölçütü: anahtar — gerçek LiteLLM'de oluşturulur, bir kez gösterilir, silinir. */
import { expect, test } from "@playwright/test"

import { expectNoHorizontalScroll, snap } from "./support.ts"

test("anahtar: oluştur (çift tıklama tek anahtar) → bir kez göster → sil", async ({ page }, info) => {
  const name = `e2e-${info.project.name}-${Date.now().toString(36)}`
  let posts = 0
  page.on("request", (r) => {
    if (r.method() === "POST" && r.url().endsWith("/api/api-keys")) posts++
  })

  await page.goto("/api-keys")
  await expect(page.getByRole("heading", { name: "Başlangıç kılavuzu" })).toBeVisible()
  await expectNoHorizontalScroll(page)
  await snap(page, info, "20-anahtarlar")

  await page
    .getByRole("button", { name: /anahtar(ını)? oluştur/i })
    .first()
    .click()
  const dialog = page.getByRole("dialog")
  await expect(page.getByLabel("Ad", { exact: true })).toBeFocused()

  // Doğrulama: geçersiz ad → Türkçe alan hatası, istek gitmez
  await page.getByLabel("Ad", { exact: true }).fill("-kotu")
  await dialog.getByRole("button", { name: "Anahtar oluştur" }).click()
  await expect(page.getByLabel("Ad", { exact: true })).toHaveAttribute("aria-invalid", "true")
  expect(posts).toBe(0)

  await page.getByLabel("Ad", { exact: true }).fill(name)
  await page.getByLabel("Hız sınırı (istek/dk)").fill("60")
  await dialog.getByRole("button", { name: "Anahtar oluştur" }).dblclick()

  const secret = dialog.locator('pre[aria-label="API anahtarı"] code')
  await expect(secret).toHaveText(/^sk-\S{10,}$/)
  expect(posts).toBe(1)
  const secretValue = (await secret.textContent()) ?? ""
  await snap(page, info, "21-anahtar-bir-kez")

  // Anahtar gösterilirken Esc kapatmaz
  await page.keyboard.press("Escape")
  await expect(secret).toBeVisible()
  await dialog.getByRole("button", { name: "Kopyaladım, kapat" }).click()
  await expect(dialog).toBeHidden()

  // Liste: maskeli anahtar, gizli değer sayfada yok
  const visibleRow = page.locator("li, tr").filter({ hasText: name }).filter({ visible: true }).first()
  await expect(visibleRow).toBeVisible()
  await expect(page.locator("body")).not.toContainText(secretValue) // bir daha gösterilmez

  // Sil
  await visibleRow.getByRole("button", { name: `${name} anahtarını sil` }).click()
  await page.getByRole("alertdialog").getByRole("button", { name: "Anahtarı sil" }).click()
  await expect(page.getByText(`“${name}” anahtarı silindi.`)).toBeVisible()
  await expect(page.locator("li, tr").filter({ hasText: name }).filter({ visible: true })).toHaveCount(0)
})
