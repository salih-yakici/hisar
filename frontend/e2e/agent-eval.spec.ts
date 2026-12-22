/** H7 kabul ölçütü (ADR-047): alt asistan seçimi; teste yayınla → üretime al; değerlendirmede bağlı sistemden kayıt
 * → ajan beklentisiyle senaryo → koşu (kayıtlı yanıtla, bağlı sisteme gitmeden) → ajan kontrolleri. Demo MCP
 * sunucusu gerekir (MCP_DEV_HOSTS=mcp-demo, compose profili dev). */
import { expect, test } from "@playwright/test"

import { expectNoHorizontalScroll, removeAssistant, snap } from "./support.ts"

const CSRF = { "X-Hisar-CSRF": "1" }

test("ajan değerlendirmesi: alt asistan, test ortamı, kayıttan senaryo", async ({ page }, info) => {
  test.setTimeout(420_000)
  const tag = `${info.project.name} ${Date.now().toString(36)}`
  const cleanup: (() => Promise<unknown>)[] = []
  try {
    const conn = await page.request.post("/api/mcp/connections", {
      data: { name: `İK değerlendirme ${tag}`, catalog_slug: "org-hr-demo", secret: "demo-anahtar" },
      headers: CSRF,
    })
    expect(conn.status()).toBe(201)
    const connection = (await conn.json()) as { id: string; slug: string }
    cleanup.push(() => page.request.delete(`/api/mcp/connections/${connection.id}`, { headers: CSRF }))
    await page.request.put(`/api/mcp/connections/${connection.id}/tools`, {
      data: { tools: ["izin_bakiyesi"], write_tools: ["izin_talebi_olustur"] },
      headers: CSRF,
    })

    const create = async (name: string, definition: Record<string, unknown>) => {
      const r = await page.request.post("/api/assistants", {
        data: {
          name,
          definition: {
            model: "strong",
            tools: [],
            temperature: 0,
            output_format: "markdown",
            max_tool_calls: 4,
            stream: true,
            ...definition,
          },
        },
        headers: CSRF,
      })
      expect(r.status()).toBe(201)
      const a = (await r.json()) as { id: string; slug: string }
      cleanup.unshift(() => removeAssistant(page, a.id))
      await page.request.post(`/api/assistants/${a.id}/publish`, { data: { note: "İlk" }, headers: CSRF })
      return a
    }
    const policy = await create(`Politika ${tag}`, { system_prompt: "Sen politika asistanısın. Kısa cevap ver." })
    const hr = await create(`İK ${tag}`, {
      system_prompt: "Sen İK asistanısın. İzin bakiyesini izin_bakiyesi aracıyla bul. Kısa cevap ver.",
      mcp: [connection.slug],
      mcp_write: true,
    })

    // ③ Yetenekler › Alt asistanlar
    await page.goto(`/assistants/${hr.id}?step=capabilities`)
    await page.getByRole("button", { name: /^Alt asistanlar/ }).click()
    await page.getByRole("checkbox", { name: `Politika ${tag}` }).check()
    await page.getByLabel("Ne zaman sorulsun?").fill("Politika ve yan haklar soruları")
    const summary = page.getByRole("complementary", { name: "Özet" })
    await expect(summary).toContainText("Alt asistanlar")
    await expect(summary).toContainText(`Politika ${tag}`)
    await expectNoHorizontalScroll(page)
    await snap(page, info, "84-alt-asistan")
    await page.getByRole("button", { name: "Taslağı şimdi kaydet" }).click()
    await expect(page.getByText("Taslak kayıtlı.")).toBeVisible()

    // Teste yayınla → Testte: v2 → Üretime al
    await page.getByRole("button", { name: "Teste yayınla" }).click()
    const dialog = page.getByRole("dialog")
    await dialog.getByLabel("Sürüm notu").fill("Alt asistan eklendi")
    await dialog.getByRole("button", { name: "Teste yayınla" }).click()
    await expect(page.getByText("Testte: v2")).toBeVisible()
    await page.getByRole("button", { name: "Üretime al" }).click()
    const promote = page.getByRole("dialog")
    await expect(promote.getByText("Alt asistanlar")).toBeVisible()
    await snap(page, info, "85-uretime-al")
    await promote.getByRole("button", { name: "Üretime al" }).click()
    await expect(page.getByText(/v2 üretimde/)).toBeVisible()
    await expect(page.getByText("Testte: v2")).toHaveCount(0)
    expect(policy.slug).toBeTruthy()

    // Değerlendirme: bağlı sistemden kaydet → senaryo → kaydet → koş
    await page.goto(`/assistants/${hr.id}?step=evaluate`)
    await page.getByRole("tab", { name: /Soru seti/ }).click()
    await page.getByLabel("Kaydedilecek soru").fill("1002 numaralı personelin kalan izni kaç gün?")
    await page.getByRole("button", { name: "Çalıştır ve kaydet" }).click()
    await expect(page.getByText(/Senaryo eklendi: 1 beklenen araç, 1 kayıtlı yanıt/)).toBeVisible({
      timeout: 200_000,
    })
    const editor = page.getByRole("list", { name: "Soru seti" })
    await expect(editor.getByLabel("Araç adı (1)")).toHaveValue("izin_bakiyesi")
    await expect(editor.getByLabel("Kayıtlı yanıt (1)")).toHaveValue(/1002/)
    await expectNoHorizontalScroll(page)
    await snap(page, info, "86-kayittan-senaryo")
    await page.getByRole("button", { name: "Soru setini kaydet" }).click()
    await expect(page.getByText("Soru seti kaydedildi (1 soru).")).toBeVisible()
    await page.getByRole("button", { name: "Değerlendirmeyi başlat" }).click()
    await expect(page.getByText("Bitti")).toBeVisible({ timeout: 200_000 })
    const row = page.getByRole("list", { name: "Sonuçlar" }).getByRole("listitem").first()
    await row.locator("summary").click()
    await expect(row.getByRole("list", { name: "Kesin kontroller" })).toContainText("Beklenen araçlar")
    await expect(row.getByText(/Adımlar \(\d+\)/)).toBeVisible()
    await snap(page, info, "87-ajan-sonuc")
  } finally {
    for (const step of cleanup) await step()
  }
})
