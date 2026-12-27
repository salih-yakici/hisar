/** H9 kabul ölçütü (ADR-049): Araçlar › Kurallar — kural ekle (bağlantı → araç → koşul → sonuç), kaydetmeden dene,
 * sırala, kapat, sil; bağımlılık — yazma aracı kapanınca asistan sayfasında şerit, silme onayında etkilenecek
 * asistanlar. Demo MCP sunucusu gerekir (MCP_DEV_HOSTS=mcp-demo, compose profili dev). */
import { expect, test } from "@playwright/test"

import { expectNoHorizontalScroll, removeAssistant, snap } from "./support.ts"

const CSRF = { "X-Hisar-CSRF": "1" }

test("kurum kuralı: ekle → dene → kapat → sil; bağımlılık uyarısı", async ({ page }, info) => {
  test.setTimeout(180_000)
  const tag = `${info.project.name} ${Date.now().toString(36)}`
  const cleanup: (() => Promise<unknown>)[] = []
  try {
    const conn = await page.request.post("/api/mcp/connections", {
      data: { name: `İK kural ${tag}`, catalog_slug: "org-hr-demo", secret: "demo-anahtar" },
      headers: CSRF,
    })
    expect(conn.status()).toBe(201)
    const connection = (await conn.json()) as { id: string; slug: string; name: string }
    cleanup.push(() => page.request.delete(`/api/mcp/connections/${connection.id}`, { headers: CSRF }))
    await page.request.put(`/api/mcp/connections/${connection.id}/tools`, {
      data: { tools: ["izin_bakiyesi"], write_tools: ["izin_talebi_olustur"] },
      headers: CSRF,
    })
    const created = await page.request.post("/api/assistants", {
      data: {
        name: `İK kural ${tag}`,
        definition: {
          model: "strong",
          tools: [],
          system_prompt: "Sen İK asistanısın.",
          mcp: [connection.slug],
          mcp_write: true,
        },
      },
      headers: CSRF,
    })
    expect(created.status()).toBe(201)
    const assistant = (await created.json()) as { id: string; name: string }
    cleanup.unshift(() => removeAssistant(page, assistant.id))

    // Kural ekle: izin talebinde 5 günden uzun izin engellenir
    const name = `Uzun izin ${tag}`
    await page.goto("/tools?tab=rules")
    await page
      .getByRole("button", { name: /Kural ekle|İlk kuralı ekle/ })
      .first()
      .click()
    const dialog = page.getByRole("dialog")
    await dialog.getByLabel("Kural adı").fill(name)
    await dialog.getByLabel("Bağlantı").selectOption({ label: connection.name })
    await dialog.getByLabel("Araç", { exact: true }).selectOption("izin_talebi_olustur")
    await dialog.getByRole("button", { name: "Koşul ekle" }).click()
    await dialog.getByLabel("1. koşulun alanı").fill("gun")
    await dialog.getByLabel("1. koşulun işlemi").selectOption("gte")
    await dialog.getByLabel("1. koşulun değeri").fill("6")
    await dialog.getByRole("radio", { name: "Engelle" }).check()
    await dialog.getByLabel("Mesaj (isteğe bağlı)").fill("5 günden uzun izin için İK'ya yaz.")

    // Kaydetmeden dene
    await dialog.getByRole("button", { name: "Dene", exact: true }).click()
    const trial = dialog.getByRole("region", { name: "Kuralı dene" })
    await trial.getByLabel("Araç girdisi (JSON)").fill('{"personel_no": "1001", "gun": 10}')
    await trial.getByRole("button", { name: "Sonucu gör" }).click()
    await expect(trial).toContainText(`“${name}” kuralı eşleşti.`)
    await expect(trial).toContainText("Engelle")
    await trial.getByLabel("Araç girdisi (JSON)").fill('{"personel_no": "1001", "gun": 3}')
    await trial.getByRole("button", { name: "Sonucu gör" }).click()
    await expect(trial).toContainText("Hiçbir kural eşleşmedi")
    await expectNoHorizontalScroll(page)
    await snap(page, info, "90-kural-dene")
    await dialog.getByRole("button", { name: "Kuralı ekle" }).click()
    await expect(page.getByText("Kural eklendi.")).toBeVisible()
    await page.mouse.move(0, 0) // panelin alt çubuğu bildirimin yerinde: fare üstünde kalırsa bildirim beklemede kalır
    await expect(page.getByText("Kural eklendi.")).toBeHidden({ timeout: 15_000 }) // mobilde satırı örter

    const list = page.getByRole("list", { name: "Kurallar" })
    const row = list.getByRole("listitem").filter({ hasText: name })
    await expect(row).toContainText("gun en az (≥) 6")
    await snap(page, info, "91-kurallar")
    await row.getByRole("switch", { name: `${name} kuralı etkin` }).click()
    await expect(row).toContainText("Kapalı")

    // Bağımlılık: yazma aracı kapanınca asistan uyarı verir; silme onayında etkilenecek asistanlar
    await page.request.put(`/api/mcp/connections/${connection.id}/tools`, {
      data: { tools: ["izin_bakiyesi"], write_tools: [] },
      headers: CSRF,
    })
    await page.goto(`/assistants/${assistant.id}`)
    const strip = page.getByRole("region", { name: "Bağımlılık uyarıları" })
    await strip.getByRole("button", { expanded: false }).click()
    await expect(strip).toContainText("açık yazma aracı kalmadı")
    await expectNoHorizontalScroll(page)
    await snap(page, info, "92-bagimlilik-seridi")

    await page.goto("/tools")
    const bound = page.getByRole("list", { name: "Bağladıkların" }).getByRole("listitem")
    await bound.filter({ hasText: connection.name }).getByRole("button").click()
    await page
      .getByRole("dialog", { name: connection.name, exact: true })
      .getByRole("button", { name: "Sil", exact: true })
      .click()
    await expect(page.getByRole("alertdialog")).toContainText(`Etkilenecek asistanlar: ${assistant.name}`)
    await page.getByRole("button", { name: "Vazgeç" }).click()

    // Kuralı sil
    await page.goto("/tools?tab=rules")
    await row.getByRole("button", { name: `${name} kuralını sil` }).click()
    await page.getByRole("button", { name: "Kuralı sil" }).click()
    await expect(list.getByText(name)).toHaveCount(0)
  } finally {
    for (const step of cleanup) await step()
  }
})
