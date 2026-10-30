/** OT O1 kabul ölçütü (ADR-073): yönetici yayındaki asistana zamanlanmış görev verir (form: kalıp → cron), "Şimdi
 * çalıştır" DBOS zamanlamasını tetikler, koşu görev sahibinin anahtarıyla agent-service'te arka planda çalışır ve
 * görev geçmişinde tamamlanmış cevapla görünür; durdur / başlat; görev ve asistan sonda silinir. */
import { expect, test } from "@playwright/test"

import { expectNoHorizontalScroll, removeAssistant, snap } from "./support.ts"

const CSRF = { "X-Hisar-CSRF": "1" }

test("görev: oluştur → şimdi çalıştır → geçmiş → durdur", async ({ page }, info) => {
  test.setTimeout(300_000)
  const tag = `${info.project.name}-${Date.now().toString(36)}`
  const created = await page.request.post("/api/assistants", {
    data: {
      name: `Günaydın ${tag}`,
      definition: { model: "strong", tools: [], temperature: 0, system_prompt: "Tek kısa cümleyle cevap ver." },
    },
    headers: CSRF,
  })
  expect(created.status()).toBe(201)
  const assistant = (await created.json()) as { id: string; name: string }
  await page.request.post(`/api/assistants/${assistant.id}/publish`, { data: { note: "İlk" }, headers: CSRF })
  const name = `Sabah notu ${tag}`
  try {
    await page.goto("/tasks")
    await expect(page.getByRole("heading", { name: "Görevler", level: 1 })).toBeVisible()
    await page.getByRole("button", { name: "Görev ekle" }).first().click()
    const dialog = page.getByRole("dialog")
    await dialog.getByLabel("Görev adı").fill(name)
    await dialog.getByLabel("Asistan").selectOption({ label: assistant.name })
    await dialog.getByLabel("Görevin işi").fill("Bugün için kısa bir motivasyon cümlesi yaz.")
    await dialog.getByLabel("Ne zaman çalışsın").selectOption("weekly")
    await dialog.getByLabel("Gün").selectOption("1")
    await dialog.getByLabel("Saat").fill("09:15")
    await expectNoHorizontalScroll(page)
    await snap(page, info, "g1-gorev-formu")
    await dialog.getByRole("button", { name: "Görevi oluştur" }).click()
    await expect(page.getByText("Görev oluşturuldu.", { exact: false })).toBeVisible()
    const row = page.getByRole("list", { name: "Görevler" }).locator("li").filter({ hasText: name })
    await expect(row).toContainText("Etkin")
    await expect(row).toContainText("Her Pazartesi 09:15")

    await row.getByRole("button", { name: `${name} görevini şimdi çalıştır` }).click()
    await expect(page.getByText("Görev kuyruğa alındı", { exact: false })).toBeVisible()
    await row.getByRole("link", { name }).click()
    const history = page.getByRole("list", { name: "Görev geçmişi" })
    await expect(history.locator("li").first()).toContainText("Tamamlandı", { timeout: 180_000 })
    await history.locator("li").first().getByText("Cevabı göster").click()
    await expect(history.locator("li").first().locator("p.whitespace-pre-line").first()).not.toBeEmpty()
    await expectNoHorizontalScroll(page)
    await snap(page, info, "g2-gorev-gecmisi")

    await page.getByRole("button", { name: `${name} görevini durdur` }).click()
    await expect(page.getByText("Görev durduruldu.")).toBeVisible()
    await expect(page.getByText("Durduruldu", { exact: true })).toBeVisible()
    await expect(page.getByRole("button", { name: `${name} görevini şimdi çalıştır` })).toBeDisabled()
  } finally {
    const tasks = (await (await page.request.get("/api/tasks")).json()) as { id: string; name: string }[]
    for (const t of tasks.filter((x) => x.name === name))
      await page.request.delete(`/api/tasks/${t.id}`, { headers: CSRF })
    await removeAssistant(page, assistant.id)
  }
})
