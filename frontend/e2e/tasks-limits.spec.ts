/** OT O4 §10 (ADR-076 eki): kurum sahibi Ayarlar › Görevler › Görev ayarları'ndan kademe 4 eşiğini platform aralığında
 * değiştirir (pilotta gevşetir), satırda "Kurum değiştirdi" görünür, "Varsayılana dön" geri alır; platform satırları
 * yalnızca okunur. İki boyut aynı kurumda koşar: her biri ayrı anahtarı kullanır. */
import { expect, test } from "@playwright/test"

import { expectNoHorizontalScroll, snap } from "./support.ts"

const CSRF = { "X-Hisar-CSRF": "1" }
type Limits = { limits: { key: string; value: number; default: number; set_by: string | null }[] }

test("görev ayarları: kademe 4 eşiği → kurum değiştirdi → varsayılana dön", async ({ page }, info) => {
  const [key, label, value] =
    info.project.name === "mobile"
      ? ["task_full_max_lowerings", "Kademe inişi en çok", "2"]
      : ["task_full_max_failure_pct", "Başarısız yazma en çok (%)", "10"]
  const row = async () =>
    ((await (await page.request.get("/api/tasks/limits")).json()) as Limits).limits.find((r) => r.key === key)!
  if ((await row()).set_by === "tenant")
    await page.request.post(`/api/tasks/limits/${key}/reset`, { data: {}, headers: CSRF }) // önceki koşudan kalan
  const initial = await row()
  try {
    await page.goto("/settings?section=gorevler")
    await page.locator("summary", { hasText: "Görev ayarları" }).click()
    const input = page.getByLabel(label)
    await expect(input).toHaveValue(String(initial.value))
    await expect(page.getByRole("region", { name: "Platform (operatör)" }).getByRole("textbox")).toHaveCount(0)
    await expect(page.getByRole("region", { name: "Platform (operatör)" }).getByRole("spinbutton")).toHaveCount(0)
    await input.fill("999")
    const item = page.getByRole("listitem").filter({ has: input })
    await expect(item.getByRole("button", { name: "Kaydet" })).toBeDisabled() // aralık dışı
    await input.fill(value)
    await item.getByRole("button", { name: "Kaydet" }).click()
    await expect(page.getByText(`“${label}” ${value} oldu.`)).toBeVisible()
    await expect(item.getByText("Kurum değiştirdi")).toBeVisible()
    expect(await row()).toMatchObject({ value: Number(value), set_by: "tenant" })
    await expectNoHorizontalScroll(page)
    await snap(page, info, "o4-gorev-ayarlari")
    await item.getByRole("button", { name: "Varsayılana dön" }).click()
    await expect(page.getByText(`“${label}” varsayılana döndü.`)).toBeVisible()
    await expect(input).toHaveValue(String(initial.default))
    expect((await row()).set_by).toBeNull()
  } finally {
    if ((await row()).set_by === "tenant")
      await page.request.post(`/api/tasks/limits/${key}/reset`, { data: {}, headers: CSRF })
  }
})
