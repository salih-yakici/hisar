/** H8 kabul ölçütü (ADR-048): webhook ayarı — adres ekle, imza sırrı bir kez görünür, deneme bildirimi çıkış
 * vekilinden demo alıcıya teslim edilir, sil. Demo alıcı gerekir (compose profili dev, MCP_DEV_HOSTS=mcp-demo). */
import { expect, test } from "@playwright/test"

import { expectNoHorizontalScroll, snap } from "./support.ts"

test("webhook: ekle → sır bir kez → deneme teslim edilir → sil", async ({ page }, info) => {
  test.setTimeout(120_000)
  const url = `http://mcp-demo:8000/webhook?e2e=${info.project.name}-${Date.now().toString(36)}`
  await page.goto("/anahtarlar")
  const panel = page.getByRole("region", { name: "Webhook bildirimleri" })
  await panel.getByLabel("Adres").fill(url)
  await panel.getByRole("button", { name: "Webhook ekle" }).click()
  await expect(page.getByText("Webhook eklendi.")).toBeVisible()
  await expect(panel.getByRole("status")).toContainText("yalnızca şimdi görünür")
  await expect(panel.getByRole("status").locator("code")).toContainText("whsec_")
  await expectNoHorizontalScroll(page)
  await snap(page, info, "88-webhook-sir")
  await panel.getByRole("button", { name: "Kaydettim" }).click()
  await expect(panel.getByRole("status")).toHaveCount(0)

  const row = panel.getByRole("list", { name: "Webhook adresleri" }).getByRole("listitem").filter({ hasText: url })
  await row.getByRole("button", { name: "Deneme gönder" }).click()
  await expect(page.getByText("Deneme bildirimi kuyruğa alındı.")).toBeVisible()
  const deliveries = row.getByRole("list", { name: "Son teslimler" })
  await expect(async () => {
    await row.getByRole("button", { name: "Teslimleri gizle" }).click()
    await row.getByRole("button", { name: "Son teslimler" }).click()
    await expect(deliveries).toContainText("Teslim edildi", { timeout: 2_000 })
  }).toPass({ timeout: 60_000 })
  await snap(page, info, "89-webhook-teslim")

  await row.getByRole("button", { name: `${url} adresini sil` }).click()
  await row.getByRole("button", { name: "Sil", exact: true }).click()
  await expect(panel.getByRole("list", { name: "Webhook adresleri" }).getByText(url)).toHaveCount(0)
})
