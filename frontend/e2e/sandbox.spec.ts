/** H5 kabul ölçütü (ADR-042): kod çalıştırma açık asistan — formda anahtar, sohbette ham ek isteği ve 24 saat notu,
 * gerçek sandbox'ta kod adımı; indirme ucu yetkisiz / bilinmeyen dosyaya 404. */
import { expect, test } from "@playwright/test"

import { expectNoHorizontalScroll, snap } from "./support.ts"

const CSRF = { "X-Hisar-CSRF": "1" }

test("sandbox: kod çalıştırma anahtarı → sohbette kod adımı; ham ek kısa süreli", async ({ page }, info) => {
  test.setTimeout(240_000)
  const name = `Veri asistanı ${info.project.name} ${Date.now().toString(36)}`
  const created = await page.request.post("/api/assistants", {
    data: {
      name,
      definition: {
        model: "strong",
        system_prompt: "Sen veri asistanısın. Hesapları her zaman kod_calistir aracıyla yap. Kısa cevap ver.",
        tools: [],
        temperature: 0,
        output_format: "markdown",
        max_tool_calls: 6,
        stream: true,
        mcp_write: false,
        code_exec: true,
      },
    },
    headers: CSRF,
  })
  expect(created.status()).toBe(201)
  const assistant = (await created.json()) as { id: string }

  // Form: Yetenekler'de anahtar açık ve açıklamalı
  await page.goto(`/asistanlar/${assistant.id}?adim=yetenek`)
  const toggle = page.getByRole("switch", { name: "Kod çalıştırma (sandbox)" })
  await expect(toggle).toBeChecked()
  await expect(page.getByText(/ağsız bir ortamda çalışır; veri binadan çıkmaz/)).toBeVisible()
  await expectNoHorizontalScroll(page)
  await snap(page, info, "98-kod-calistirma")
  expect(
    (
      await page.request.post(`/api/assistants/${assistant.id}/publish`, { data: { note: "İlk" }, headers: CSRF })
    ).status()
  ).toBe(200)

  // Sohbet: ek ham dosya olarak istenir, not 24 saat der
  await page.goto(`/sohbet?ile=${assistant.id}`)
  await expect(page.getByText(/kod çalıştırması için 24 saat saklanır/)).toBeVisible()
  const upload = page.waitForRequest((r) => r.url().includes("/api/chat/attachments") && r.method() === "POST")
  await page.locator("input[type=file]").setInputFiles({
    name: "satislar.txt",
    mimeType: "text/plain",
    buffer: Buffer.from("Ege 120\nMarmara 300\n"),
  })
  expect((await upload).url()).toContain("raw=true")
  await expect(page.getByRole("list", { name: "Eklenen dosyalar" })).toContainText(/satislar\.txt.*karakter/)
  const input = page.getByRole("textbox", { name: "Mesajın" })
  await input.fill("kod_calistir aracıyla print(6*7) çalıştır ve sonucu yaz.")
  await input.press("Enter")
  await expect(page.getByRole("button", { name: "Beğendim" })).toBeVisible({ timeout: 200_000 })
  await page
    .getByText(/adım attı/)
    .last()
    .click()
  await expect(page.getByText("Kod çalıştırdı (python)").first()).toBeVisible()
  await expect(page.getByLabel("Çıktı").first()).toContainText("42")
  await snap(page, info, "99-sohbet-kod")

  // İndirme: bilinmeyen dosya 404 (varlığı da söylenmez)
  const missing = await page.request.get("/api/files/00000000-0000-0000-0000-000000000001")
  expect(missing.status()).toBe(404)
  await page.request.delete(`/api/assistants/${assistant.id}`, { headers: CSRF })
})
