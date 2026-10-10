/** H4 kabul ölçütü (ADR-045): kurum skill'i yaz → yayınla → asistana seç → asistanı yayınla → skill v2 → yayın
 * penceresinde "v1 → v2". Platform deposu okunur. */
import { expect, test } from "@playwright/test"

import { expectNoHorizontalScroll, snap } from "./support.ts"

const CSRF = { "X-Hisar-CSRF": "1" }

test("skill: yaz → yayınla → asistanda seç → skill v2 asistan yayınında görünür", async ({ page }, info) => {
  const id = Date.now().toString(36)
  const title = `E2E skill ${info.project.name} ${id}`

  // Platform deposu: görev ve biçim skill'leri, yönerge okunur
  await page.goto("/skiller?sekme=platform")
  await expect(page.getByRole("heading", { name: "Görev skill'leri" })).toBeVisible()
  const jql = page.locator("li").filter({ hasText: "JQL yazımı" })
  await jql.getByRole("button", { name: "Yönergeyi oku" }).click()
  await expect(jql.getByText("statusCategory").first()).toBeVisible()
  await expectNoHorizontalScroll(page)
  await snap(page, info, "95-skill-platform")

  // Kurum skill'i: ad → kısa ad önerisi, görev türü, ek dosya; taslak olarak oluştur
  await page.goto("/skiller/yeni")
  await page.getByLabel("Ad", { exact: true }).fill(title)
  await expect(page.getByLabel("Kısa ad")).toHaveValue(`e2e-skill-${info.project.name}-${id}`)
  await page.getByLabel("Açıklama").fill("Kurumun proje kodu sorulduğunda yükle.")
  await page.getByLabel("Yönerge").fill("Kurumun proje kodu ZEBRA-42.")
  await page.getByRole("button", { name: "Dosya ekle" }).click()
  await page.getByLabel("İçerik").fill("Ek not.")
  await page.getByRole("button", { name: "Taslak olarak oluştur" }).click()
  await expect(page.getByRole("heading", { name: title, level: 1 })).toBeVisible()
  await expect(page.getByText("Asistanlara seçilemez")).toBeVisible()
  await expectNoHorizontalScroll(page)
  await snap(page, info, "96-skill-duzenle")

  // Yayınla: tarama uyarısı yok, not zorunlu
  await page.getByRole("button", { name: "Yayınla", exact: true }).click()
  const dialog = page.getByRole("dialog", { name: "Skill'i yayınla" })
  await expect(dialog.getByText("İstem enjeksiyonu taramasında uyarı yok.")).toBeVisible()
  await dialog.getByLabel("Sürüm notu").fill("İlk")
  await dialog.getByRole("button", { name: "Yayınla" }).click()
  await expect(page.getByText("Yayında: v1")).toBeVisible()

  // Asistan: Yetenekler'de Görev grubunda kurum skill'i, seç → yayınla
  const created = await page.request.post("/api/assistants", {
    data: { template_slug: "genel-dokuman", name: `Skill asistanı ${info.project.name} ${id}` },
    headers: CSRF,
  })
  const assistant = (await created.json()) as { id: string }
  await page.goto(`/asistanlar/${assistant.id}?adim=yetenek`)
  await page.getByRole("button", { name: /^Skill'ler/ }).click()
  const card = page.locator("label").filter({ hasText: title })
  await expect(card).toContainText("Kurum · v1")
  await card.getByRole("checkbox").check()
  await page.getByRole("button", { name: "Taslağı şimdi kaydet" }).click()
  await expect(page.getByText("Taslak kayıtlı.")).toBeVisible()
  await page.getByRole("button", { name: "Yayınla", exact: true }).click()
  const publish = page.getByRole("dialog", { name: "Taslağı yayınla" })
  await publish.getByLabel("Sürüm notu").fill("Skill eklendi")
  await publish.getByRole("button", { name: "Yayınla" }).click()
  await expect(page.getByText("Yayında: v1")).toBeVisible()

  // Skill v2 yayınla → asistanda "yeni sürüm var", pencerede v1 → v2
  const slug = `e2e-skill-${info.project.name}-${id}`
  const body = {
    title,
    description: "Kurumun proje kodu sorulduğunda yükle.",
    kind: "gorev",
    category: "",
    body: "Kurumun proje kodu KAPLAN-7.",
    files: {},
  }
  expect((await page.request.put(`/api/skills/${slug}`, { data: body, headers: CSRF })).status()).toBe(200)
  expect(
    (await page.request.post(`/api/skills/${slug}/publish`, { data: { note: "v2" }, headers: CSRF })).status()
  ).toBe(200)
  await page.reload()
  await expect(page.getByText("Skill'lerin yeni sürümü var")).toBeVisible()
  await page.getByRole("button", { name: "Yayınla", exact: true }).click()
  await expect(page.getByRole("dialog", { name: "Taslağı yayınla" })).toContainText(
    `Skill güncellendi: ${title} v1 → v2`
  )
  await snap(page, info, "97-asistan-skill-guncelleme")
  await page.keyboard.press("Escape")

  // Kullanım + temizlik
  await page.goto(`/skiller/${slug}`)
  await expect(page.getByRole("region", { name: "Kullanan asistanlar" })).toContainText("Skill asistanı")
  await page.getByRole("button", { name: "Sil", exact: true }).click()
  await page.getByRole("alertdialog").getByRole("button", { name: "Skill'i sil" }).click()
  await expect(page).toHaveURL(/\/skiller$/)
  await page.request.delete(`/api/assistants/${assistant.id}`, { headers: CSRF })
})
