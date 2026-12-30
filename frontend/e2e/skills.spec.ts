/** H4 kabul ölçütü (ADR-045): kurum skill'i yaz → yayınla → Skill'ler sayfasında gör ve düzenle (SKL) → asistana seç →
 * asistanı yayınla → skill v2 → yayın penceresinde "v1 → v2". Platform deposu okunur. */
import { expect, test } from "@playwright/test"

import { expectNoHorizontalScroll, removeAssistant, snap } from "./support.ts"

const CSRF = { "X-Hisar-CSRF": "1" }

test("skill: yaz → yayınla → asistanda seç → skill v2 asistan yayınında görünür", async ({ page }, info) => {
  const id = Date.now().toString(36)
  const title = `E2E skill ${info.project.name} ${id}`

  // Sayfa Hepsi ile açılır (SKL): hazır skill aranır, karta tıklayınca yönerge önizlemede okunur
  await page.goto("/skills")
  await page.getByRole("searchbox", { name: "Skill'lerde ara" }).fill("jql")
  await page.getByRole("button", { name: "JQL yazımı", exact: true }).click()
  await expect(page.getByRole("dialog").getByText("statusCategory").first()).toBeVisible()
  await page.keyboard.press("Escape")
  await expectNoHorizontalScroll(page)
  await snap(page, info, "95-skill-platform")

  // Kurum skill'i: ad → kısa ad önerisi, görev türü, ek dosya; taslak olarak oluştur
  await page.goto("/skills/new")
  await page.getByLabel("Ad", { exact: true }).fill(title)
  await expect(page.getByLabel("Kısa ad")).toHaveValue(`e2e-skill-${info.project.name}-${id}`)
  await page.getByLabel("Açıklama").fill("Kurumun proje kodu sorulduğunda yükle.")
  await page.getByLabel("Yönerge").fill("Kurumun proje kodu ZEBRA-42.")
  // Boş dosya açık satırla gelir; metin kutusu dosyanın yoluyla adlı (DYS)
  await page.getByRole("button", { name: "Boş dosya yaz" }).click()
  await page.getByRole("textbox", { name: "references/dosya-1.md içeriği" }).fill("Ek not.")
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

  // Skill'ler sayfası: kurumun skill'i süzgeç seçmeden kendi bölümünde; karttaki "Düzenle" düzenleyiciyi açar (SKL)
  await page.goto("/skills")
  await page.getByRole("searchbox", { name: "Skill'lerde ara" }).fill(title)
  const own = page.getByRole("region", { name: "Kurumunun skill'leri" }).getByRole("article")
  await expect(own).toHaveCount(1)
  await expect(own.getByText("Yayında: v1")).toBeVisible()
  await expectNoHorizontalScroll(page)
  await snap(page, info, "96b-skill-kurum-karti")
  await own.getByRole("link", { name: `${title}: düzenle`, exact: true }).click()
  await expect(page).toHaveURL(new RegExp(`/skills/e2e-skill-${info.project.name}-${id}$`))
  await expect(page.getByRole("heading", { name: title, level: 1 })).toBeVisible()

  // Asistan: Yetenekler'de Görev grubunda kurum skill'i, seç → yayınla
  const created = await page.request.post("/api/assistants", {
    data: { template_slug: "general-document", name: `Skill asistanı ${info.project.name} ${id}` },
    headers: CSRF,
  })
  const assistant = (await created.json()) as { id: string }
  await page.goto(`/assistants/${assistant.id}?step=capabilities`)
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
    kind: "task",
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
  await page.goto(`/skills/${slug}`)
  await expect(page.getByRole("region", { name: "Kullanan asistanlar" })).toContainText("Skill asistanı")
  await page.getByRole("button", { name: "Sil", exact: true }).click()
  await page.getByRole("alertdialog").getByRole("button", { name: "Skill'i sil" }).click()
  await expect(page).toHaveURL(/\/skills$/)
  await removeAssistant(page, assistant.id)
})
