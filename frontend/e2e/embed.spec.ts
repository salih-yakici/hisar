/** 1.10.7 kabul ölçütü (ADR-020): asistanı müşterinin sayfasına göm — izinli adreste SDK ile açılır ve cevap
 * verir; izinsiz adreste iframe hiç açılmaz. API anahtarı yalnızca "sunucu" tarafında (bu test) kullanılır. */
import { createServer, type Server } from "node:http"
import type { AddressInfo } from "node:net"

import { expect, test } from "@playwright/test"

import { expectNoHorizontalScroll, snap } from "./support.ts"

const API = process.env.E2E_API_URL ?? "http://api.localhost:8088"
const CSRF = { "X-Hisar-CSRF": "1" }

/** Müşterinin sayfası: gerçek bir yerel sunucu (127.0.0.1, rastgele port). Yönlendirilmiş (route) sayfa
 * Chrome'un yerel ağ korumasına takılır; sunucuda API genel adreste olduğundan bu yalnızca test ayrıntısı. */
async function hostServer(page: () => string): Promise<{ origin: string; server: Server }> {
  const server = createServer((_, res) => {
    res.writeHead(200, { "Content-Type": "text/html; charset=utf-8" })
    res.end(page())
  })
  await new Promise<void>((resolve) => server.listen(0, "127.0.0.1", resolve))
  return { origin: `http://127.0.0.1:${(server.address() as AddressInfo).port}`, server }
}

function hostPage(token: string) {
  return `<!doctype html><html lang="tr"><head><meta charset="utf-8"><title>İK portalı</title></head>
<body><h1>İK portalı</h1><div id="assistant"></div>
<script src="${API}/embed/v1/widget.js"></script>
<script>Hisar.mount({ target: "#assistant", token: ${JSON.stringify(token)}, height: 480 })</script>
</body></html>`
}

test("gömme: ayar → sunucuda belirteç → izinli sayfada sohbet; izinsiz sayfada açılmaz", async ({ page }, info) => {
  test.setTimeout(180_000)
  const name = `Gömme ${info.project.name} ${Date.now().toString(36)}`
  let token = ""
  const allowed = await hostServer(() => hostPage(token))
  const denied = await hostServer(() => hostPage(token))
  test.info().attach("adresler", { body: `${allowed.origin} ${denied.origin}` })

  const created = await page.request.post("/api/assistants", {
    data: { template_slug: "general-document", name },
    headers: CSRF,
  })
  expect(created.status()).toBe(201)
  const assistant = (await created.json()) as { id: string; model_name: string }
  // Gömme ve API yalnızca yayındaki sürümle (ADR-043)
  const published = await page.request.post(`/api/assistants/${assistant.id}/publish`, {
    data: { note: "İlk sürüm" },
    headers: CSRF,
  })
  expect(published.status()).toBe(200)

  // Portal: son adımda "Sitene göm" sekmesi
  await page.goto(`/assistants/${assistant.id}?step=try`)
  await page.getByRole("tab", { name: "Sitene göm" }).click()
  const panel = page.getByRole("region", { name: "Uygulamana göm" })
  await expect(panel).toBeVisible()
  await panel.getByRole("switch", { name: "Gömmeye izin ver" }).click()
  await panel.getByLabel("İzinli adresler").fill(`${allowed.origin}\nhttps://*.erp.example.test`)
  await panel.getByRole("button", { name: "Gömme ayarını kaydet" }).click()
  await expect(page.getByText("Gömme açıldı.")).toBeVisible()
  await expect(panel.getByLabel("HTML", { exact: true })).toContainText("Hisar.mount(")
  await expectNoHorizontalScroll(page)
  await snap(page, info, "80-gomme-ayar")

  // Müşterinin sunucusu: API anahtarıyla 15 dakikalık belirteç
  const keyRes = await page.request.post("/api/api-keys", {
    data: { name: `gomme-${info.project.name}` },
    headers: CSRF,
  })
  const apiKey = ((await keyRes.json()) as { key: string }).key
  const session = await page.request.post(`${API}/v1/embed/sessions`, {
    headers: { Authorization: `Bearer ${apiKey}` },
    data: { assistant: assistant.model_name },
  })
  expect(session.status()).toBe(201)
  token = ((await session.json()) as { token: string }).token
  expect(token).toMatch(/^hes_/)

  // İzinli adres: SDK iframe'i açar, sohbet çalışır
  await page.goto(`${allowed.origin}/`)
  const frame = page.frameLocator('iframe[title="Asistan"]')
  await expect(frame.getByRole("heading", { name })).toBeVisible()
  await frame.getByLabel("Sorunu yaz").fill("Merhaba, neler yapabilirsin?")
  await frame.getByLabel("Sorunu yaz").press("Enter")
  await expect(frame.locator(".msg.bot")).toBeVisible({ timeout: 120_000 })
  await snap(page, info, "81-gomme-sayfa")

  // İzinsiz adres: aynı belirteçle bile iframe içeriği yüklenmez (CSP frame-ancestors)
  await page.goto(`${denied.origin}/`)
  await expect(page.locator('iframe[title="Asistan"]')).toBeAttached()
  // Sayfanın load olayı alt çerçevelerin yüklenmesini (engellenen dahil) bekler: sabit bekleme yok
  await page.waitForLoadState("load")
  await expect(page.frameLocator('iframe[title="Asistan"]').getByLabel("Sorunu yaz")).toHaveCount(0)
  allowed.server.close()
  denied.server.close()
})
