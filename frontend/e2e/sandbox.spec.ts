/** H5 kabul ölçütü (ADR-042): kod çalıştırma açık asistan — formda anahtar, sohbette ham ek isteği ve 24 saat notu,
 * gerçek sandbox'ta kod adımı; indirme ucu yetkisiz / bilinmeyen dosyaya 404. */
import { expect, test } from "@playwright/test"

import { expectNoHorizontalScroll, removeAssistant, snap } from "./support.ts"

const CSRF = { "X-Hisar-CSRF": "1" }

test("sandbox: kod çalıştırma anahtarı → sohbette kod adımı; ham ek kısa süreli", async ({ page }, info) => {
  test.setTimeout(240_000)
  const name = `Veri asistanı ${info.project.name} ${Date.now().toString(36)}`
  const created = await page.request.post("/api/assistants", {
    data: {
      name,
      definition: {
        model: "strong",
        system_prompt: "Sen veri asistanısın. Hesapları her zaman run_code aracıyla yap. Kısa cevap ver.",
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

  // Form: Yetenekler › Araçlar'da (bölüm kapalı başlar) satır seçili ve açıklamalı
  await page.goto(`/assistants/${assistant.id}?step=capabilities`)
  await page.getByRole("button", { name: /^Araçlar/ }).click()
  const toggle = page.getByRole("checkbox", { name: "Kod çalıştırma (sandbox)" })
  await expect(toggle).toBeChecked()
  await expect(page.getByText(/ağsız bir ortamda çalışır; veri binadan çıkmaz/)).toBeVisible()
  await expectNoHorizontalScroll(page)
  await snap(page, info, "98-kod-calistirma")
  expect(
    (
      await page.request.post(`/api/assistants/${assistant.id}/publish`, { data: { note: "İlk" }, headers: CSRF })
    ).status()
  ).toBe(200)

  // Sohbet: ek ham dosya olarak istenir, not 24 saat der ("Verilerin nasıl saklanır" penceresinde, SBN)
  await page.goto(`/chat?assistant=${assistant.id}`)
  await page.getByRole("button", { name: "Verilerin nasıl saklanır" }).click()
  const notes = page.getByRole("dialog", { name: "Verilerin nasıl saklanır" })
  await expect(notes.getByText(/kod çalıştırması için 24 saat saklanır/)).toBeVisible()
  await page.keyboard.press("Escape")
  await expect(notes).toBeHidden()
  const upload = page.waitForRequest((r) => r.url().includes("/api/chat/attachments") && r.method() === "POST")
  await page.locator("input[type=file]").setInputFiles({
    name: "satislar.txt",
    mimeType: "text/plain",
    buffer: Buffer.from("Ege 120\nMarmara 300\n"),
  })
  expect((await upload).url()).toContain("raw=true")
  await expect(page.getByRole("list", { name: "Eklenen dosyalar" })).toContainText(/satislar\.txt.*karakter/)
  const input = page.getByRole("textbox", { name: "Mesajın" })
  await input.fill("run_code aracıyla print(6*7) çalıştır ve sonucu yaz.")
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
  await removeAssistant(page, assistant.id)
})

// SB: doğal dilli istek (TL'nin denemesi, 2026-10-16): asistan ya gerçekten kod çalıştırıp dosya teslim eder ya da
// dürüstçe üretemediğini söyler; aracı çağırmadan sahte indirme bağlantısı vermez.
test("sandbox: doğal dille Excel isteği → gerçek dosya ya da dürüst ileti, sahte bağlantı yok", async ({
  page,
}, info) => {
  test.setTimeout(660_000) // yerel model: yeniden deneme + yedek model zinciri
  const created = await page.request.post("/api/assistants", {
    data: {
      name: `Veri ${info.project.name} ${Date.now().toString(36)}`,
      definition: {
        model: "strong",
        system_prompt: "Sen veri analizi asistanısın.",
        tools: [],
        temperature: 0.2,
        code_exec: true,
      },
    },
    headers: CSRF,
  })
  expect(created.status()).toBe(201)
  const assistant = (await created.json()) as { id: string }
  try {
    const published = await page.request.post(`/api/assistants/${assistant.id}/publish`, {
      data: { note: "İlk" },
      headers: CSRF,
    })
    expect(published.status()).toBe(200)
    await page.goto(`/chat?assistant=${assistant.id}`)
    const input = page.getByRole("textbox", { name: "Mesajın" })
    await input.fill(
      "2000: 27,2 milyar dolar; 2001: 31,3; 2002: 35,1; 2017: 157; 2018: 168; 2020: 169,5; 2021: 213; 2023: 255,8; " +
        "2024: 262; 2025: 273,4. Bu verileri bir Excel'e koy ve yıllara göre büyümeyi hesaplayıp ver."
    )
    await input.press("Enter")
    await expect(page.getByRole("button", { name: "Beğendim" })).toBeVisible({ timeout: 620_000 })
    const chat = page.getByRole("list", { name: "Sohbet" })
    const delivered = chat.getByRole("list", { name: "Üretilen dosyalar" })
    const honest = chat.getByText(/Dosyayı üretemedim/)
    await expect(delivered.or(honest).first()).toBeVisible()
    if (await delivered.count()) await expect(delivered.getByRole("link")).toContainText(/\.xlsx/)
    await expect(chat.locator('a[href*="output/"]')).toHaveCount(0) // sahte bağlantı yok
    await snap(page, info, "99b-sohbet-excel")
  } finally {
    await removeAssistant(page, assistant.id)
  }
})
