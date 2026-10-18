/** AY kabul ölçütü: asistana grup erişimi — yönetici sihirbazda "Kimler kullanabilir"e grup yazar, listede rozet
 * görünür; o grupta olmayan üye (gerçek Keycloak + Mailpit daveti) asistanı listede görmez, doğrudan adreste
 * bulamaz; herkese açık asistanı görür. Sonda asistanlar ve davetli silinir. */
import { expect, test } from "@playwright/test"

import { expectNoHorizontalScroll, signInInvited, snap, waitForMailLink } from "./support.ts"

const CSRF = { "X-Hisar-CSRF": "1" }

test("asistan erişimi: gruba kısıtlı asistanı grubu dışındaki üye görmez", async ({ page, browser }, info) => {
  test.setTimeout(180_000)
  const tag = `${info.project.name}-${Date.now().toString(36)}`
  const member = `e2e-uye-${tag}@portal.test`
  const password = `Uye-${tag}-A1!`

  const created: string[] = []
  const make = async (name: string) => {
    const r = await page.request.post("/api/assistants", {
      data: { name, definition: { model: "strong", tools: [], system_prompt: "Kısa cevap ver." } },
      headers: CSRF,
    })
    expect(r.status()).toBe(201)
    const a = (await r.json()) as { id: string; name: string }
    created.push(a.id)
    const p = await page.request.post(`/api/assistants/${a.id}/publish`, { data: { note: "İlk" }, headers: CSRF })
    expect(p.ok()).toBe(true)
    return a
  }
  const invited = await page.request.post("/api/users", {
    data: { email: member, role: "member", groups: ["ik"] },
    headers: CSRF,
  })
  expect(invited.status()).toBe(201)
  const inviteLink = await waitForMailLink(
    member,
    /http:\/\/localhost:8180\/realms\/hisar\/login-actions\/action-token\S+/
  )
  const other = await browser.newContext({ storageState: { cookies: [], origins: [] } })
  const otherPage = await other.newPage()
  try {
    const open = await make(`Herkese açık ${tag}`)
    const finance = await make(`Muhasebe ${tag}`)

    // 1. Yönetici: sihirbaz › Temel › Kimler kullanabilir
    await page.goto(`/asistanlar/${finance.id}?adim=temel`)
    const field = page.getByLabel("Kimler kullanabilir")
    await expect(field).toHaveValue("")
    await field.fill("finans")
    await page.getByRole("button", { name: "Taslağı şimdi kaydet" }).click()
    await expect(page.getByText(/taslağı kaydedildi/)).toBeVisible()
    await expect(field).toHaveValue("finans")
    await expectNoHorizontalScroll(page)
    await snap(page, info, "a1-kimler-kullanabilir")
    // Geçersiz grup alanın altında
    await field.fill("Finans Ekibi")
    await page.getByRole("button", { name: "Taslağı şimdi kaydet" }).click()
    await expect(page.getByText(/“finans ekibi” geçersiz/)).toBeVisible()

    // 2. Listede rozet
    await page.goto("/asistanlar")
    const card = page.getByRole("article").filter({ hasText: finance.name }).first()
    await expect(card.getByText("finans grubuna açık")).toBeVisible()
    await snap(page, info, "a2-liste-rozet")

    // 3. Grubu dışındaki üye: listede yok, adreste bulunamadı; açık asistan görünür
    await signInInvited(otherPage, member, password, inviteLink)
    await otherPage.goto("/asistanlar")
    const cards = otherPage.getByRole("article")
    await expect(cards.filter({ hasText: open.name })).toHaveCount(1)
    await expect(cards.filter({ hasText: finance.name })).toHaveCount(0)
    await expectNoHorizontalScroll(otherPage)
    await snap(otherPage, info, "a3-uye-listesi")
    const direct = await otherPage.request.get(`/api/assistants/${finance.id}`)
    expect(direct.status()).toBe(404)
  } finally {
    await other.close()
    for (const id of created) await page.request.delete(`/api/assistants/${id}`, { headers: CSRF })
    await page.request.delete(`/api/users/${((await invited.json()) as { id: string }).id}`, { headers: CSRF })
  }
})
