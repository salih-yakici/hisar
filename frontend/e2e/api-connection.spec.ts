/** H11 kabul ölçütü (ADR-051, ARC): Araç ekle › REST API (OpenAPI adresi) → işlemler önizlenir (DELETE seçilmez) → bağla →
 * ayrıntıda uçlar → operatör onayı → Dene (gerçek yanıt) → asistan aracı köprü üzerinden kullanır. Demo REST sunucusu gerekir
 * (compose profili dev, MCP_DEV_HOSTS=mcp-demo). */
import { expect, test } from "@playwright/test"

import { approveMcp, expectNoHorizontalScroll, removeAssistant, snap } from "./support.ts"

const CSRF = { "X-Hisar-CSRF": "1" }

test("REST API: OpenAPI → bağla → onay → dene → asistan kullanır", async ({ page }, info) => {
  test.setTimeout(300_000)
  const name = `İK REST ${info.project.name} ${Date.now().toString(36)}`
  const cleanup: (() => Promise<unknown>)[] = []
  try {
    await page.goto("/tools")
    await page.getByRole("button", { name: "Araç ekle" }).click()
    const dialog = page.getByRole("dialog")
    await dialog.getByRole("button", { name: /^REST API/ }).click()
    await dialog.getByLabel("Bağlantı adı").fill(name)
    await dialog.getByText("OpenAPI belgem var").click() // uçlar belgeden; varsayılan "Kendim ekleyeceğim"
    await dialog.getByRole("textbox", { name: "OpenAPI adresi" }).fill("http://mcp-demo:8000/rest/openapi.json")
    await dialog.getByRole("button", { name: "İşlemleri göster" }).click()
    const ops = dialog.getByRole("region", { name: "İşlemler" })
    await expect(ops).toContainText("izinBakiyesi")
    await expect(ops.getByRole("checkbox", { name: "talepSil işlemini al" })).not.toBeChecked()
    await expect(dialog.getByLabel("Temel adres")).toHaveValue("http://mcp-demo:8000/rest")
    await dialog.getByLabel("Başlık adı").fill("X-API-Key")
    await dialog.getByLabel("Anahtar ya da belirteç").fill("demo-anahtar")
    await expectNoHorizontalScroll(page)
    await snap(page, info, "95-rest-api-onizleme")
    await dialog.getByRole("button", { name: "Bağla", exact: true }).click()
    await expect(page.getByText(/REST API bağlandı/)).toBeVisible()
    // Bağlanınca ayrıntı paneli açılır: seçilen uçlar orada, DELETE alınmadı
    const panel = page.getByRole("dialog", { name, exact: true })
    const endpoints = panel.getByRole("list", { name: "Uçlar" })
    await expect(endpoints).toContainText("/izin/{personel_no}")
    await expect(endpoints).not.toContainText("DELETE")

    const list = (await (await page.request.get("/api/mcp/connections")).json()) as { id: string; name: string }[]
    const conn = list.find((c) => c.name === name)!
    cleanup.push(() => page.request.delete(`/api/mcp/connections/${conn.id}`, { headers: CSRF }))
    approveMcp(conn.id)

    await page.goto("/tools")
    const row = page.getByRole("list", { name: "Bağladıkların" }).getByRole("listitem").filter({ hasText: name })
    await expect(row).toContainText("REST API")
    await row.getByRole("button").click()
    await panel.getByRole("button", { name: "Dene", exact: true }).click()
    const tryDialog = page.getByRole("dialog", { name: `${name}: dene` })
    await tryDialog.getByLabel("Girdi (JSON)").fill('{"personel_no": "1001"}')
    await tryDialog.getByRole("button", { name: "Çalıştır" }).click()
    await expect(tryDialog.locator("pre")).toContainText('"kalan_gun": 14')
    await snap(page, info, "96-rest-api-dene")
    await page.keyboard.press("Escape")

    // Asistan: aracı köprü üzerinden çağırır (yerel model ara sıra aracı atlar: en çok 3 deneme)
    await page.request.put(`/api/mcp/connections/${conn.id}/tools`, {
      data: { tools: ["izinBakiyesi"], write_tools: ["izinTalebiOlustur"] },
      headers: CSRF,
    })
    const slug = (
      (await (await page.request.get(`/api/mcp/connections`)).json()) as { id: string; slug: string }[]
    ).find((c) => c.id === conn.id)!.slug
    const created = await page.request.post("/api/assistants", {
      data: {
        name: `REST asistan ${Date.now().toString(36)}`,
        definition: {
          model: "strong",
          tools: [],
          temperature: 0,
          system_prompt: "Sen İK asistanısın. İzin bakiyesini izinBakiyesi aracıyla personel numarasıyla bul.",
          mcp: [slug],
        },
      },
      headers: CSRF,
    })
    const assistant = (await created.json()) as { id: string }
    cleanup.unshift(() => removeAssistant(page, assistant.id))
    await page.request.post(`/api/assistants/${assistant.id}/publish`, { data: { note: "İlk" }, headers: CSRF })
    let steps: { tool: string; ok: boolean }[] = []
    for (let i = 0; i < 3 && !steps.some((s) => s.tool.endsWith("/izinBakiyesi") && s.ok); i++) {
      const r = await page.request.post(`/api/assistants/${assistant.id}/chat`, {
        data: { messages: [{ role: "user", content: "1001 numaralı personelin kalan izni kaç gün?" }] },
        headers: CSRF,
        timeout: 200_000,
      })
      const body = (await r.json()) as { steps?: { tool: string; ok: boolean }[] }
      steps = body.steps ?? []
    }
    expect(steps.some((s) => s.tool.endsWith("/izinBakiyesi") && s.ok)).toBe(true)
  } finally {
    for (const step of cleanup) await step()
  }
})
