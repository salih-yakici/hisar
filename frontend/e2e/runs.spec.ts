/** H10 kabul ölçütü (ADR-050): genel asistanla bir koşu → Analitik › Koşular listesinde görünür → tek koşunun
 * içeriksiz özeti ve adımları ("Ne yaptı", KAY); soru metni ekranda yok. Gerçek model gerekir. */
import { expect, test } from "@playwright/test"

import { ASSISTANT_NAME, expectNoHorizontalScroll, snap } from "./support.ts"

const CSRF = { "X-Hisar-CSRF": "1" }

test("koşu izi: sohbet → Koşular → ne yaptı", async ({ page }, info) => {
  test.setTimeout(180_000)
  const question = `Tek kelimeyle selam ver (${info.project.name}).`
  // Yerel model ara sıra boş döner; korumaya rağmen kurtarılamazsa empty_answer — en çok 3 deneme
  let ok = false
  for (let i = 0; i < 3 && !ok; i++) {
    const r = await page.request.post("/api/chat", {
      data: { message: question },
      headers: CSRF,
      timeout: 150_000,
    })
    ok = r.ok()
  }
  expect(ok).toBe(true)

  await page.goto("/analytics/runs?assistant=general-assistant&channel=portal")
  await expect(page).toHaveTitle("Koşular · Hisar")
  const list = page.getByRole("list", { name: "Koşular" })
  const row = list.getByRole("link").first()
  await expect(row).toContainText(ASSISTANT_NAME)
  await expect(row).toContainText("Cevaplandı")
  await expectNoHorizontalScroll(page)
  await snap(page, info, "93-kosular")

  await row.click()
  await expect(page).toHaveURL(/\/analytics\/runs\/[0-9a-f-]{36}$/)
  await expect(page.getByText("Model turu", { exact: true })).toBeVisible() // özet sayılarda
  const steps = page.getByRole("region", { name: "Ne yaptı" }).getByRole("list", { name: "Adımlar" })
  await expect(steps.getByText("Cevabı yazdı").first()).toBeVisible()
  await expect(page.getByText(question)).toHaveCount(0) // içerik yok (ANAYASA §7.7)
  await expectNoHorizontalScroll(page)
  await snap(page, info, "94-kosu-izi")

  await page.getByRole("link", { name: "Koşular" }).first().click()
  await expect(page).toHaveURL(/\/analytics\/runs/)
})
