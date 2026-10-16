/** 1.10.5 kabul ölçütü: playground — yayındaki asistanı dene; gerçek model çağrısı, ölçü satırı, "Kodu al".
 * Düz model kipi UX1'de kalktı: eski `?mod=model` bağlantısı asistan kipini açar. */
import { expect, test } from "@playwright/test"

import { expectNoHorizontalScroll, snap } from "./support.ts"

const CSRF = { "X-Hisar-CSRF": "1" }

test("playground: asistanla sohbet → süre/token → kod örneği", async ({ page }, info) => {
  test.setTimeout(180_000) // yerel model yanıtı onlarca saniye sürebilir

  const created = await page.request.post("/api/assistants", {
    data: {
      name: `Playground ${info.project.name} ${Date.now().toString(36)}`,
      definition: {
        model: "medium",
        system_prompt: "Tek cümleyle, Türkçe cevap ver.",
        tools: [],
        temperature: 0.2,
      },
    },
    headers: CSRF,
  })
  expect(created.status()).toBe(201)
  const assistant = (await created.json()) as { id: string; slug: string }
  try {
    const published = await page.request.post(`/api/assistants/${assistant.id}/publish`, {
      data: { note: "İlk" },
      headers: CSRF,
    })
    expect(published.status()).toBe(200)

    await page.goto(`/playground?mod=model&asistan=${assistant.id}`)
    await expect(page.getByRole("heading", { name: "Playground", level: 1 })).toBeVisible()
    await expect(page.getByLabel("Asistan", { exact: true })).toHaveValue(assistant.id)
    await expect(page.getByRole("button", { name: "Düz model" })).toHaveCount(0)
    await expectNoHorizontalScroll(page)
    await snap(page, info, "60-playground")

    const input = page.getByRole("textbox", { name: "Asistanı dene" })
    await input.fill("Merhaba, bugün nasılsın?")
    await input.press("Enter")
    // Akış: metin yazıldıkça gelir; sonda ölçü satırı
    const answer = page.getByRole("list", { name: "Sohbet" }).getByText(/çıktı token/)
    await expect(answer).toBeVisible({ timeout: 150_000 })
    await expectNoHorizontalScroll(page)
    await snap(page, info, "61-playground-cevap")

    // Kodu al: asistanın API adı (assistant:<slug>), rol değil
    await page.getByRole("button", { name: "Kodu al" }).click()
    const dialog = page.getByRole("dialog", { name: "Uygulamandan çağır" })
    await expect(dialog.locator("pre[aria-label=Terminal]")).toContainText(`"model": "assistant:${assistant.slug}"`)
    await dialog.getByRole("tab", { name: "Python" }).click()
    await expect(dialog.locator("pre[aria-label=Python]")).toContainText(`model="assistant:${assistant.slug}"`)
    await snap(page, info, "62-playground-kod")
    await page.keyboard.press("Escape")
    await expect(dialog).toBeHidden()

    // SB: playground'da dosya eki — eklenen dosyanın metni modele gider
    await page.locator("input[type=file]").setInputFiles({
      name: "notlar.txt",
      mimeType: "text/plain",
      buffer: Buffer.from("Toplantı notu: proje başlangıcı 12 Mart.\n"),
    })
    await expect(page.getByRole("list", { name: "Eklenen dosyalar" })).toContainText(/notlar\.txt.*karakter/) // yükleme bitti
    await input.fill("Ekteki notta proje ne zaman başlıyor? Yalnızca tarihi yaz.")
    await input.press("Enter")
    await expect(
      page
        .getByRole("list", { name: "Sohbet" })
        .getByText(/12 Mart/)
        .last()
    ).toBeVisible({
      timeout: 150_000,
    })
  } finally {
    await page.request.delete(`/api/assistants/${assistant.id}`, { headers: CSRF })
  }
})
