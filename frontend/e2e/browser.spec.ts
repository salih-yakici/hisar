/** TA kabul ölçütü (ADR-078): Koruma'da kurumun izin listesi → asistanda "Web tarayıcısı" → sohbette gerçek tarayıcı
 * izinli sitede sayfayı açar; forma yazma onay kartına düşer, onayla aynı tarayıcıda yapılır. Form gönderilmez. */
import { expect, test } from "@playwright/test"

import { expectNoHorizontalScroll, removeAssistant, snap } from "./support.ts"

const CSRF = { "X-Hisar-CSRF": "1" }
const DOMAIN = "httpbin.org" // herkese açık deneme formu (https://httpbin.org/forms/post); gönderilmez

test("web tarayıcısı: izin listesi → anahtar → sayfa açılır, forma yazma onaylı", async ({ page }, info) => {
  test.skip(info.project.name === "mobile", "Tarayıcı akışı bir kez (masaüstü); mobilde yalnızca form görünümü")
  test.setTimeout(480_000)
  const features = ((await (await page.request.get("/api/auth/me")).json()) as { features?: { browser?: boolean } })
    .features
  test.skip(!features?.browser, "Bu kurulumda BROWSER_ENABLED kapalı")

  await page.goto("/guardrails")
  const panel = page.getByRole("region", { name: "İnternet erişimi" })
  await panel.getByLabel("Alan adı").fill(DOMAIN)
  await panel.getByRole("button", { name: "Alan adı ekle" }).click()
  await expect(panel.getByRole("list", { name: "İzinli alan adları" })).toContainText(DOMAIN)

  const created = await page.request.post("/api/assistants", {
    data: {
      name: `Tarayıcı ${Date.now().toString(36)}`,
      definition: {
        model: "strong",
        system_prompt:
          "Sen web formu asistanısın. Önce browser_navigate ile sayfayı aç, sonra browser_snapshot ile öğeleri gör; alana yazmak için browser_type aracını snapshot'taki ref ile kullan. Formu gönderme.",
        tools: [],
        temperature: 0,
        max_tool_calls: 8,
        browser: true,
      },
    },
    headers: CSRF,
  })
  expect(created.status()).toBe(201)
  const assistant = (await created.json()) as { id: string }
  try {
    await page.goto(`/assistants/${assistant.id}?step=capabilities`)
    await page.getByRole("button", { name: /^Araçlar/ }).click() // bölüm kapalı başlar
    await expect(page.getByRole("checkbox", { name: "Web tarayıcısı" })).toBeChecked()
    await expectNoHorizontalScroll(page)
    await snap(page, info, "98-web-tarayicisi")
    expect(
      (
        await page.request.post(`/api/assistants/${assistant.id}/publish`, { data: { note: "İlk" }, headers: CSRF })
      ).status()
    ).toBe(200)

    await page.goto(`/chat?assistant=${assistant.id}`)
    const input = page.getByRole("textbox", { name: "Mesajın" })
    const card = page.getByRole("group", { name: "Onayın gerekiyor" })
    // Yerel model ara sıra aracı çağırmadan cevaplar: kart gelmezse istek yinelenir (en çok 3 kez)
    for (let attempt = 0; attempt < 3 && (await card.count()) === 0; attempt++) {
      const before = await page.getByRole("button", { name: "Beğendim" }).count()
      await input.fill(
        `https://${DOMAIN}/forms/post sayfasını aç ve "Customer name" alanına Ayşe Yılmaz yaz. Formu gönderme.`
      )
      await input.press("Enter")
      await expect
        .poll(async () => (await page.getByRole("button", { name: "Beğendim" }).count()) + (await card.count()), {
          timeout: 200_000,
        })
        .toBeGreaterThan(before)
    }
    await expect(card).toContainText(/browser_(type|fill_form)/)
    await expect(card).toContainText("Ayşe Yılmaz")
    await snap(page, info, "99-web-tarayicisi-onay")
    await card.getByRole("button", { name: "Onayla" }).click()
    await expect(page.getByText("Onaylandı ve çalıştırıldı.")).toBeVisible({ timeout: 200_000 })
  } finally {
    await removeAssistant(page, assistant.id)
    await page.goto("/guardrails")
    const row = page.getByRole("region", { name: "İnternet erişimi" }).getByRole("listitem").filter({ hasText: DOMAIN })
    await row.getByRole("button", { name: `${DOMAIN} alan adını kaldır` }).click()
    await row.getByRole("button", { name: "Kaldır", exact: true }).click()
    await expect(row).toHaveCount(0)
  }
})
