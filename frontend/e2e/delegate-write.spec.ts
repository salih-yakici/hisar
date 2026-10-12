/** H14 kabul ölçütü (ADR-054): alt asistanın yazma önerisi üst asistanın sohbetinde onay kartı olur ("Alt asistan …
 * bunu yapmak istiyor"); onaylanınca önce alt, sonra üst çalıştırma sürer. Demo MCP sunucusu gerekir
 * (MCP_DEV_HOSTS=mcp-demo, compose profili dev). */
import { expect, test } from "@playwright/test"

import { expectNoHorizontalScroll, snap } from "./support.ts"

const CSRF = { "X-Hisar-CSRF": "1" }

test("alt asistan: yazma önerisi üstte onay kartı → onay → zincir sürer", async ({ page }, info) => {
  test.setTimeout(420_000)
  const tag = `${info.project.name} ${Date.now().toString(36)}`
  const cleanup: (() => Promise<unknown>)[] = []
  try {
    const conn = await page.request.post("/api/mcp/connections", {
      data: { name: `İK zincir ${tag}`, catalog_slug: "kurum-ik-demo", secret: "demo-anahtar" },
      headers: CSRF,
    })
    expect(conn.status()).toBe(201)
    const connection = (await conn.json()) as { id: string; slug: string }
    cleanup.unshift(() => page.request.delete(`/api/mcp/connections/${connection.id}`, { headers: CSRF }))
    expect(
      (
        await page.request.put(`/api/mcp/connections/${connection.id}/tools`, {
          data: { tools: ["izin_bakiyesi"], write_tools: ["izin_talebi_olustur"] },
          headers: CSRF,
        })
      ).status()
    ).toBe(200)
    let streak = 0
    await expect
      .poll(
        async () => {
          const ok = (await page.request.get(`/api/mcp/connections/${connection.id}/tools`)).ok()
          streak = ok ? streak + 1 : 0
          return streak
        },
        { timeout: 60_000, intervals: [1000] }
      )
      .toBeGreaterThanOrEqual(3)

    const make = async (name: string, definition: Record<string, unknown>) => {
      const r = await page.request.post("/api/assistants", { data: { name, definition }, headers: CSRF })
      expect(r.status()).toBe(201)
      const a = (await r.json()) as { id: string; model_name: string }
      cleanup.unshift(() => page.request.delete(`/api/assistants/${a.id}`, { headers: CSRF }))
      const pub = await page.request.post(`/api/assistants/${a.id}/publish`, { data: { note: "İlk" }, headers: CSRF })
      expect(pub.status()).toBe(200)
      return { ...a, slug: a.model_name.replace(/^assistant:/, "") }
    }
    const writer = await make(`İzin yazıcı ${tag}`, {
      model: "strong",
      system_prompt:
        "Sen izin işlemleri asistanısın. İzin talebi istenirse soru sormadan HEMEN izin_talebi_olustur aracını çağır; araç onay ister, sen yalnızca çağır. Kısa cevap ver.",
      tools: [],
      temperature: 0,
      max_tool_calls: 4,
      mcp: [connection.slug],
      mcp_write: true,
    })
    const boss = await make(`İK yöneticisi ${tag}`, {
      model: "strong",
      system_prompt: `Sen İK yönlendirme asistanısın. İzin talebi işlerini kendin yapamazsın: soru sormadan HEMEN asistana_sor aracıyla "${writer.slug}" asistanına ilet (soru alanına kullanıcının isteğini aynen yaz). Kısa cevap ver.`,
      tools: [],
      temperature: 0,
      max_tool_calls: 4,
      delegates: [{ assistant: writer.slug, when: "İzin talebi oluşturmak" }],
    })

    // Formda alt asistanın bilgisi: onaylı yazma açık
    await page.goto(`/asistanlar/${boss.id}?adim=yetenek`)
    await page.getByRole("button", { name: /Diğer asistanlar/ }).click()
    await expect(page.getByText("Onaylı yazma açık: yazma işlemleri onayına gelir").first()).toBeVisible()

    await page.goto(`/sohbet?ile=${boss.id}`)
    const input = page.getByRole("textbox", { name: "Mesajın" })
    const card = page.getByRole("group", { name: "Onayın gerekiyor" })
    // Yerel model ara sıra aracı çağırmadan cevaplar: kart gelmezse istek yinelenir (en çok 3 kez)
    for (let attempt = 0; attempt < 3 && (await card.count()) === 0; attempt++) {
      const before = await page.getByRole("button", { name: "Beğendim" }).count()
      await input.fill("1002 numaralı personel için 3 günlük izin talebi oluştur.")
      await input.press("Enter")
      await expect
        .poll(async () => (await page.getByRole("button", { name: "Beğendim" }).count()) + (await card.count()), {
          timeout: 200_000,
        })
        .toBeGreaterThan(before)
    }
    await expect(card).toContainText(`Alt asistan ${writer.slug} bunu yapmak istiyor`)
    await expect(card).toContainText("izin_talebi_olustur")
    await expectNoHorizontalScroll(page)
    await snap(page, info, "99-alt-asistan-onay")
    await card.getByRole("button", { name: "Onayla" }).click()
    await expect(page.getByText("Onaylandı ve çalıştırıldı.")).toBeVisible({ timeout: 200_000 })
  } finally {
    for (const step of cleanup) await step()
  }
})
