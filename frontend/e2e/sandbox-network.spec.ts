/** H13 kabul ölçütü (ADR-053): Koruma'da kurumun izin listesi → asistanda "İnternete çıkabilir" → sohbette gerçek
 * sandbox izinli alana HTTPS ile çıkar; çalışma alanı konuşma boyunca korunur (ikinci turda önceki dosya okunur). */
import { expect, test } from "@playwright/test"

import { expectNoHorizontalScroll, snap } from "./support.ts"

const CSRF = { "X-Hisar-CSRF": "1" }

test("sandbox ağı: izin listesi → internete çıkabilir → izinli alana HTTPS, çalışma alanı korunur", async ({
  page,
}, info) => {
  test.setTimeout(420_000)
  // Projeler paralel koşar: her biri kendi alanıyla (liste kurum geneli)
  const domain = info.project.name === "mobile" ? "example.org" : "example.com"

  // 1. Koruma › Kod çalıştırmada internet erişimi
  await page.goto("/koruma")
  const panel = page.getByRole("region", { name: "Kod çalıştırmada internet erişimi" })
  await panel.getByLabel("Alan adı").fill("10.0.0.5")
  await panel.getByRole("button", { name: "Alan adı ekle" }).click()
  await expect(panel.getByRole("alert")).toContainText("Alan adı geçersiz")
  await panel.getByLabel("Alan adı").fill(`https://${domain.toUpperCase()}/`)
  await panel.getByLabel("Not (isteğe bağlı)").fill("e2e")
  await panel.getByRole("button", { name: "Alan adı ekle" }).click()
  const list = panel.getByRole("list", { name: "İzinli alan adları" })
  await expect(list).toContainText(domain)
  await expectNoHorizontalScroll(page)
  await snap(page, info, "95-sandbox-izin-listesi")

  const created = await page.request.post("/api/assistants", {
    data: {
      name: `Ağlı veri ${info.project.name} ${Date.now().toString(36)}`,
      definition: {
        model: "strong",
        system_prompt: "Sen veri asistanısın. İstenen kodu kod_calistir aracıyla aynen çalıştır, sonucu kısaca yaz.",
        tools: [],
        temperature: 0,
        max_tool_calls: 4,
        code_exec: true,
        code_network: true,
      },
    },
    headers: CSRF,
  })
  expect(created.status()).toBe(201)
  const assistant = (await created.json()) as { id: string }
  try {
    // 2. Form: anahtar kod çalıştırmanın altında, açık
    await page.goto(`/asistanlar/${assistant.id}?adim=yetenek`)
    await expect(page.getByRole("switch", { name: "İnternete çıkabilir" })).toBeChecked()
    await snap(page, info, "96-internete-cikabilir")
    expect(
      (
        await page.request.post(`/api/assistants/${assistant.id}/publish`, { data: { note: "İlk" }, headers: CSRF })
      ).status()
    ).toBe(200)

    // 3. Sohbet: izinli alana HTTPS + dosya yaz; ikinci turda aynı çalışma alanından oku
    await page.goto(`/sohbet?ile=${assistant.id}`)
    const input = page.getByRole("textbox", { name: "Mesajın" })
    await input.fill(
      `kod_calistir aracıyla şu Python kodunu aynen çalıştır: import urllib.request, secrets; v = secrets.token_hex(4); open('kalici.txt', 'w').write(v); print('deger', v, 'durum', urllib.request.urlopen(urllib.request.Request('https://${domain}/', headers={'User-Agent': 'Mozilla/5.0'}), timeout=15).status)`
    )
    await input.press("Enter")
    await expect(page.getByRole("button", { name: "Beğendim" })).toBeVisible({ timeout: 200_000 })
    await page
      .getByText(/adım attı/)
      .last()
      .click()
    const first = page.getByLabel("Çıktı").last()
    await expect(first).toContainText("durum 200")
    const value = /deger ([0-9a-f]{8})/.exec((await first.textContent()) ?? "")?.[1]
    expect(value).toBeTruthy()

    // Değer rastgele: ancak çalışma alanındaki dosyadan okunabilir
    await input.fill(
      "Dosyanın içeriğini tahmin etme. kod_calistir aracını mutlaka çağır ve şu Python kodunu aynen çalıştır: print('okunan', open('kalici.txt').read())"
    )
    await input.press("Enter")
    await expect(page.getByRole("button", { name: "Beğendim" })).toHaveCount(2, { timeout: 200_000 })
    await expect(page.getByText(/adım attı/)).toHaveCount(2)
    await page
      .getByText(/adım attı/)
      .last()
      .click()
    await expect(page.getByLabel("Çıktı").last()).toContainText(`okunan ${value}`)
    await snap(page, info, "97-sandbox-ag-sohbet")
  } finally {
    await page.request.delete(`/api/assistants/${assistant.id}`, { headers: CSRF })
    // 4. Listeden kaldır (arayüzden)
    await page.goto("/koruma")
    const row = page
      .getByRole("region", { name: "Kod çalıştırmada internet erişimi" })
      .getByRole("listitem")
      .filter({ hasText: domain })
    await row.getByRole("button", { name: `${domain} alan adını kaldır` }).click()
    await row.getByRole("button", { name: "Kaldır", exact: true }).click()
    await expect(row).toHaveCount(0)
  }
})
