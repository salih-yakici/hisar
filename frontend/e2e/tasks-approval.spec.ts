/** OT O2 kabul ölçütü (ADR-073 eki): kademe 2 görev dış sistemin imzalı olayıyla tetiklenir; asistanın yazma işlemi
 * sahibinin Görevler sayfasındaki onay kutusuna düşer; onaylanınca koşu arka planda sürer ve geçmişte tamamlanır.
 * Demo MCP sunucusu gerekir (MCP_DEV_HOSTS=mcp-demo, compose profili dev). */
import { createHmac } from "node:crypto"
import { expect, test } from "@playwright/test"

import { expectNoHorizontalScroll, removeAssistant, snap } from "./support.ts"

const CSRF = { "X-Hisar-CSRF": "1" }
type Approval = { task_id: string; run_id: string }
type RunRow = { id: string; status: string }

test("görev: imzalı olay → onay kutusu → onay → tamamlandı", async ({ page }, info) => {
  test.setTimeout(480_000)
  const tag = `${info.project.name}-${Date.now().toString(36)}`
  const name = `İzin olayı ${tag}`
  const cleanup: (() => Promise<unknown>)[] = []
  try {
    const conn = await page.request.post("/api/mcp/connections", {
      data: { name: `İK görev ${tag}`, catalog_slug: "kurum-ik-demo", secret: "demo-anahtar" },
      headers: CSRF,
    })
    expect(conn.status()).toBe(201)
    const connection = (await conn.json()) as { id: string; slug: string }
    cleanup.unshift(() => page.request.delete(`/api/mcp/connections/${connection.id}`, { headers: CSRF }))
    const tools = await page.request.put(`/api/mcp/connections/${connection.id}/tools`, {
      data: { tools: ["izin_bakiyesi"], write_tools: ["izin_talebi_olustur"] },
      headers: CSRF,
    })
    expect(tools.status()).toBe(200)
    await expect
      .poll(async () => (await page.request.get(`/api/mcp/connections/${connection.id}/tools`)).ok(), {
        timeout: 60_000,
      })
      .toBe(true)

    const created = await page.request.post("/api/assistants", {
      data: {
        name: `İzin görevlisi ${tag}`,
        definition: {
          model: "strong",
          system_prompt:
            "Sen izin işlemleri asistanısın. Olay verisinde personel ve gün sayısı gelir: soru sormadan HEMEN izin_talebi_olustur aracını çağır; araç onay ister, sen yalnızca çağır. Kısa cevap ver.",
          tools: [],
          temperature: 0,
          max_tool_calls: 4,
          mcp: [connection.slug],
          mcp_write: true,
        },
      },
      headers: CSRF,
    })
    expect(created.status()).toBe(201)
    const assistant = (await created.json()) as { id: string; name: string }
    cleanup.unshift(() => removeAssistant(page, assistant.id))
    await page.request.post(`/api/assistants/${assistant.id}/publish`, { data: { note: "İlk" }, headers: CSRF })

    const r = await page.request.post("/api/tasks", {
      data: {
        name,
        assistant_id: assistant.id,
        instructions: "Olay verisindeki personel için izin talebi oluştur.",
        cron: "0 3 1 1 *",
        notify: "none",
        level: 2,
      },
      headers: CSRF,
    })
    expect(r.status()).toBe(201)
    const task = (await r.json()) as { id: string }
    cleanup.unshift(() => page.request.delete(`/api/tasks/${task.id}`, { headers: CSRF }))

    // Tetik portaldan açılır; sır yalnızca bir kez görünür
    await page.goto(`/gorevler/${task.id}`)
    await expect(page.getByText("Sahibinin onayıyla yazar")).toBeVisible()
    await page.getByRole("button", { name: "İmzalı tetiği aç" }).click()
    const shown = page.getByRole("status").filter({ hasText: "Yalnızca şimdi görünür" })
    await expect(shown).toBeVisible()
    const [url, secret] = await shown.locator("code").allInnerTexts()
    expect(secret).toMatch(/^whsec_/)
    await expectNoHorizontalScroll(page)
    await snap(page, info, "g3-gorev-tetik")
    await shown.getByRole("button", { name: "Kaydettim" }).click()

    const inbox = page.getByRole("list", { name: "Onayını bekleyenler" })
    const card = inbox.getByRole("group", { name: "Onayın gerekiyor" })
    // Yerel model ara sıra aracı çağırmadan cevaplar: onay gelmezse olay yinelenir (en çok 3 kez)
    for (let attempt = 0; attempt < 3; attempt++) {
      const raw = JSON.stringify({ personel: "1002", gun: 3, deneme: attempt })
      const ts = Math.floor(Date.now() / 1000)
      const v1 = createHmac("sha256", secret).update(`${ts}.${raw}`).digest("hex")
      const sent = await page.request.post(url, {
        data: raw,
        headers: { "Content-Type": "application/json", "X-Hisar-Signature": `t=${ts},v1=${v1}` },
      })
      expect(sent.status()).toBe(202)
      let state = "wait"
      await expect
        .poll(
          async () => {
            const waiting = (await (await page.request.get("/api/tasks/approvals")).json()) as Approval[]
            if (waiting.some((a) => a.task_id === task.id)) return (state = "card")
            const runs = (await (await page.request.get(`/api/tasks/${task.id}/runs`)).json()) as { status: string }[]
            const settled = runs.length > attempt && !["queued", "running"].includes(runs[0].status)
            return (state = settled ? "done" : "wait")
          },
          { timeout: 200_000, intervals: [3000] }
        )
        .not.toBe("wait")
      if (state === "card") break
    }
    const approvals = (await (await page.request.get("/api/tasks/approvals")).json()) as Approval[]
    const runId = approvals.find((a) => a.task_id === task.id)?.run_id
    expect(runId).toBeTruthy()
    await page.goto("/gorevler")
    await expect(card.first()).toContainText("izin_talebi_olustur")
    await expect(inbox).toContainText(name)
    await expect(page.getByRole("list", { name: "Görevler" })).toContainText(name)
    await expectNoHorizontalScroll(page)
    await snap(page, info, "g4-gorev-onay-kutusu")
    await card.first().getByRole("button", { name: "Onayla" }).click()
    await expect(page.getByText("Onaylandı; görev sürüyor.")).toBeVisible()
    await expect
      .poll(
        async () => {
          const runs = (await (await page.request.get(`/api/tasks/${task.id}/runs`)).json()) as RunRow[]
          return runs.find((x) => x.id === runId)?.status
        },
        { timeout: 200_000, intervals: [3000] }
      )
      .toBe("completed")

    await page.goto(`/gorevler/${task.id}`)
    const history = page.getByRole("list", { name: "Görev geçmişi" })
    await expect(history.getByText("Tamamlandı").first()).toBeVisible()
    await snap(page, info, "g5-gorev-onaylandi")
  } finally {
    for (const step of cleanup) await step()
  }
})
