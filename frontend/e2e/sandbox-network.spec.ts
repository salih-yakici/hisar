/** H13 kabul ölçütü (ADR-053): Koruma'da kurumun izin listesi → asistanda "İnternete çıkabilir" → sohbette gerçek
 * sandbox izinli alana HTTPS ile çıkar; çalışma alanı konuşma boyunca korunur (ikinci turda önceki dosya okunur). */
import { createHash } from "node:crypto"
import { expect, test } from "@playwright/test"

import { expectNoHorizontalScroll, removeAssistant, snap } from "./support.ts"

const CSRF = { "X-Hisar-CSRF": "1" }

test("sandbox ağı: izin listesi → internete çıkabilir → izinli alana HTTPS, çalışma alanı korunur", async ({
  page,
}, info) => {
  test.setTimeout(420_000)
  // Projeler paralel koşar: her biri kendi alanıyla (liste kurum geneli)
  const domain = info.project.name === "mobile" ? "example.org" : "example.com"

  // 1. Koruma › İnternet erişimi
  await page.goto("/guardrails")
  const panel = page.getByRole("region", { name: "İnternet erişimi" })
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
        system_prompt: "Sen veri asistanısın. İstenen kodu run_code aracıyla aynen çalıştır, sonucu kısaca yaz.",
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
    // 2. Form: anahtar Araçlar'da kod çalıştırmanın altında, açık
    await page.goto(`/assistants/${assistant.id}?step=capabilities`)
    await expect(page.getByRole("switch", { name: "İnternete çıkabilir" })).toBeChecked()
    await snap(page, info, "96-internete-cikabilir")
    expect(
      (
        await page.request.post(`/api/assistants/${assistant.id}/publish`, { data: { note: "İlk" }, headers: CSRF })
      ).status()
    ).toBe(200)

    // 3. Sohbet: izinli alana HTTPS + dosya yaz; ikinci turda aynı çalışma alanından oku
    await page.goto(`/chat?assistant=${assistant.id}`)
    const input = page.getByRole("textbox", { name: "Mesajın" })
    await input.fill(
      `run_code aracıyla şu Python kodunu aynen çalıştır: import urllib.request, secrets, hashlib; v = secrets.token_hex(4); open('kalici.txt', 'w').write(v); print('ozet', hashlib.sha256(v.encode()).hexdigest(), 'durum', urllib.request.urlopen(urllib.request.Request('https://${domain}/', headers={'User-Agent': 'Mozilla/5.0'}), timeout=15).status)`
    )
    await input.press("Enter")
    await expect(page.getByRole("button", { name: "Beğendim" })).toBeVisible({ timeout: 200_000 })
    await page
      .getByRole("button", { name: /^\d+ adım/ })
      .last()
      .click()
    // Kod adımının açılan "Sonuç" metni (KAY)
    const results = page.getByRole("list", { name: "Adımlar" }).locator("details pre")
    const first = results.last()
    await expect(first).toContainText("durum 200")
    const digest = /ozet ([0-9a-f]{64})/.exec((await first.textContent()) ?? "")?.[1]
    expect(digest).toBeTruthy()

    // Değer rastgele ve sohbette yalnızca özeti var: ancak çalışma alanındaki dosyadan okunabilir
    await input.fill(
      "Dosyanın içeriğini tahmin etme. run_code aracını mutlaka çağır ve şu Python kodunu aynen çalıştır: print('okunan', open('kalici.txt').read())"
    )
    await input.press("Enter")
    await expect(page.getByRole("button", { name: "Beğendim" })).toHaveCount(2, { timeout: 200_000 })
    await expect(page.getByRole("button", { name: /^\d+ adım/ })).toHaveCount(2)
    await page
      .getByRole("button", { name: /^\d+ adım/ })
      .last()
      .click()
    const read = /okunan ([0-9a-f]{8})/.exec((await results.last().textContent()) ?? "")?.[1]
    expect(
      createHash("sha256")
        .update(read ?? "")
        .digest("hex")
    ).toBe(digest)
    await snap(page, info, "97-sandbox-ag-sohbet")
  } finally {
    await removeAssistant(page, assistant.id)
    // 4. Listeden kaldır (arayüzden)
    await page.goto("/guardrails")
    const row = page.getByRole("region", { name: "İnternet erişimi" }).getByRole("listitem").filter({ hasText: domain })
    await row.getByRole("button", { name: `${domain} alan adını kaldır` }).click()
    await row.getByRole("button", { name: "Kaldır", exact: true }).click()
    await expect(row).toHaveCount(0)
  }
})
