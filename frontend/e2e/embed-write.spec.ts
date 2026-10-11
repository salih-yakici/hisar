/** H6 kabul ölçütü (ADR-046): gömülü pencerede onaylı yazma — kurum "Yazmaya izin ver"i açar, müşterinin sunucusu
 * oturumu ziyaretçi kimliğiyle (`user`) açar, pencerede onay kartı çıkar, ziyaretçi onaylar, araç aynı
 * çalıştırmadan çalışır. Demo MCP sunucusu gerekir (MCP_DEV_HOSTS=mcp-demo, compose profili dev). */
import { createServer, type Server } from "node:http"
import type { AddressInfo } from "node:net"

import { expect, test } from "@playwright/test"

import { snap } from "./support.ts"

const API = process.env.E2E_API_URL ?? "http://api.localhost:8088"
const CSRF = { "X-Hisar-CSRF": "1" }

async function hostServer(page: () => string): Promise<{ origin: string; server: Server }> {
  const server = createServer((_, res) => {
    res.writeHead(200, { "Content-Type": "text/html; charset=utf-8" })
    res.end(page())
  })
  await new Promise<void>((resolve) => server.listen(0, "127.0.0.1", resolve))
  return { origin: `http://127.0.0.1:${(server.address() as AddressInfo).port}`, server }
}

test("gömme: yazmaya izin → ziyaretçi kimliğiyle oturum → pencerede onay kartı → onay", async ({ page }, info) => {
  test.setTimeout(300_000)
  const tag = `${info.project.name} ${Date.now().toString(36)}`
  let token = ""
  const host = await hostServer(
    () => `<!doctype html><html lang="tr"><head><meta charset="utf-8"><title>İK portalı</title></head>
<body><div id="asistan"></div><script src="${API}/embed/v1/widget.js"></script>
<script>Hisar.mount({ target: "#asistan", token: ${JSON.stringify(token)}, height: 560 })</script></body></html>`
  )

  // Demo İK bağlantısı: okuma + onaylı yazma aracı
  const conn = await page.request.post("/api/mcp/connections", {
    data: { name: `İK yazma ${tag}`, catalog_slug: "kurum-ik-demo", secret: "demo-anahtar" },
    headers: CSRF,
  })
  expect(conn.status()).toBe(201)
  const connection = (await conn.json()) as { id: string; slug: string }
  const cleanup: (() => Promise<unknown>)[] = [
    () => page.request.delete(`/api/mcp/connections/${connection.id}`, { headers: CSRF }),
  ]
  try {
    expect(
      (
        await page.request.put(`/api/mcp/connections/${connection.id}/tools`, {
          data: { tools: ["izin_bakiyesi"], write_tools: ["izin_talebi_olustur"] },
          headers: CSRF,
        })
      ).status()
    ).toBe(200)

    // LiteLLM yeni sunucuyu tüm işçilerine biraz geç yayar: araçlar art arda okunana kadar bekle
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

    const name = `İK yazma ${tag}`
    const created = await page.request.post("/api/assistants", {
      data: {
        name,
        definition: {
          model: "strong",
          system_prompt:
            "Sen İK asistanısın. Kullanıcı izin talebi isterse soru sormadan HEMEN izin_talebi_olustur aracını çağır; araç onay ister, sen yalnızca çağır. Kısa cevap ver.",
          tools: [],
          temperature: 0,
          output_format: "markdown",
          max_tool_calls: 4,
          stream: true,
          mcp: [connection.slug],
          mcp_write: true,
        },
      },
      headers: CSRF,
    })
    expect(created.status()).toBe(201)
    const assistant = (await created.json()) as { id: string; model_name: string }
    cleanup.unshift(() => page.request.delete(`/api/assistants/${assistant.id}`, { headers: CSRF }))
    expect(
      (
        await page.request.post(`/api/assistants/${assistant.id}/publish`, {
          data: { note: "İlk" },
          headers: CSRF,
        })
      ).status()
    ).toBe(200)

    // Portal: "Sitene göm" › yazmaya izin ver
    await page.goto(`/asistanlar/${assistant.id}?adim=dene`)
    await page.getByRole("tab", { name: "Sitene göm" }).click()
    const panel = page.getByRole("region", { name: "Uygulamana göm" })
    await panel.getByRole("switch", { name: "Gömmeye izin ver" }).click()
    await panel.getByLabel("İzinli adresler").fill(host.origin)
    await panel.getByRole("switch", { name: "Pencerede onaylı yazmaya izin ver" }).click()
    await panel.getByRole("button", { name: "Gömme ayarını kaydet" }).click()
    await expect(page.getByText("Gömme açıldı.")).toBeVisible()
    await expect(panel.getByLabel("HTML", { exact: true })).toBeVisible()
    await snap(page, info, "82-gomme-yazma-ayar")

    // Müşterinin sunucusu: ziyaretçi kimliğiyle oturum
    const keyRes = await page.request.post("/api/api-keys", { data: { name: `gomme-yazma-${tag}` }, headers: CSRF })
    const apiKey = ((await keyRes.json()) as { key: string }).key
    const session = await page.request.post(`${API}/v1/embed/sessions`, {
      headers: { Authorization: `Bearer ${apiKey}` },
      data: { assistant: assistant.model_name, user: { id: "e2e.ziyaretci@firma.test", name: "Deneme" } },
    })
    expect(session.status()).toBe(201)
    token = ((await session.json()) as { token: string }).token

    await page.goto(`${host.origin}/`)
    const frame = page.frameLocator('iframe[title="Asistan"]')
    // Yerel küçük model ara sıra boş cevap verip aracı çağırmaz: kart gelmezse soru yeniden sorulur (en çok 3 kez)
    const card = frame.locator(".approval")
    for (let attempt = 0; attempt < 4 && (await card.count()) === 0; attempt++) {
      const input = frame.getByLabel("Sorunu yaz")
      const replies = async () => (await frame.locator(".msg.bot").count()) + (await card.count())
      const before = await replies()
      await expect(input).toBeEnabled({ timeout: 200_000 })
      await input.fill("1002 numaralı personel için 3 günlük izin talebi oluştur.")
      await input.press("Enter")
      // Cevap ya da onay kartı gelene kadar bekle (giriş kutusunun durumu yarışa açık)
      await expect.poll(replies, { timeout: 200_000 }).toBeGreaterThan(before)
    }
    await expect(card).toContainText("Onayın gerekiyor")
    await expect(card).toContainText("izin_talebi_olustur")
    await snap(page, info, "83-gomme-onay-karti")
    const before = await frame.locator(".msg.bot").count()
    await card.getByRole("button", { name: "Onayla" }).click()
    await expect(card).toContainText("Onaylandı")
    // Onaydan sonra aynı çalıştırma sürer ve yeni cevap gelir (araç çalıştı)
    await expect(frame.locator(".msg.bot")).toHaveCount(before + 1, { timeout: 200_000 })
    await expect(frame.locator(".msg.bot").last()).not.toBeEmpty()
  } finally {
    for (const step of cleanup) await step()
    host.server.close()
  }
})
