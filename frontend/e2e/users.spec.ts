/** 1.2 kabul ölçütü: davet — gerçek Keycloak hesabı + Mailpit kurulum e-postası; düzenle; çıkar. */
import { expect, test } from "@playwright/test"

import { expectNoHorizontalScroll, loadRun, mailCount, snap } from "./support.ts"

test("kullanıcı: davet → e-posta gider → grupları düzenle → kurumdan çıkar; son sahip korunur", async ({
  page,
}, info) => {
  const run = loadRun()
  const invitee = `e2e-davet-${info.project.name}-${Date.now().toString(36)}@portal.test`
  const row = () => page.locator("li, tr").filter({ hasText: invitee }).filter({ visible: true }).first()

  await page.goto("/kullanicilar")
  await expect(page.locator("li, tr").filter({ hasText: run.email }).filter({ visible: true }).first()).toContainText(
    "Sen"
  )
  await expectNoHorizontalScroll(page)

  // Davet (grup doğrulaması: Türkçe karakter reddedilir, düzeltilince gider)
  await page.getByRole("button", { name: "Kişi davet et" }).click()
  await page.getByLabel("E-posta").fill(invitee)
  await page.getByLabel("Gruplar").fill("Finans, çağrı")
  await page.getByRole("button", { name: "Davet et" }).click()
  await expect(page.getByLabel("Gruplar")).toHaveAttribute("aria-invalid", "true")
  await page.getByLabel("Gruplar").fill("Finans, cagri")
  await page.getByRole("button", { name: "Davet et" }).click()

  await expect(row()).toBeVisible()
  await expect(row()).toContainText("finans")
  await expect.poll(() => mailCount(invitee), { timeout: 15_000 }).toBe(1)
  await snap(page, info, "30-kullanicilar")

  // Grupları düzenle
  await row()
    .getByRole("button", { name: `${invitee} kişisini düzenle` })
    .click()
  await page.getByLabel("Gruplar").fill("ik")
  await page.getByRole("button", { name: "Kaydet" }).click()
  await expect(row()).toContainText("ik")
  await expect(row()).not.toContainText("finans")

  // Son sahip kendini düşüremez (sunucu: last_owner)
  const self = page.locator("li, tr").filter({ hasText: run.email }).filter({ visible: true }).first()
  await self.getByRole("button", { name: `${run.email} kişisini düzenle` }).click()
  await page.getByLabel("Rol").selectOption("admin")
  await page.getByRole("button", { name: "Kaydet" }).click()
  await expect(page.getByLabel("Rol")).toHaveAttribute("aria-invalid", "true")
  await snap(page, info, "31-son-sahip")
  await page.keyboard.press("Escape")

  // Çıkar
  await row()
    .getByRole("button", { name: `${invitee} kişisini kurumdan çıkar` })
    .click()
  await page.getByRole("alertdialog").getByRole("button", { name: "Kurumdan çıkar" }).click()
  await expect(page.getByText(`${invitee} kurumdan çıkarıldı.`)).toBeVisible()
  await expect(page.locator("li, tr").filter({ hasText: invitee }).filter({ visible: true })).toHaveCount(0)
})
