/** Koruma sayfası (KS): kurum varsayılanı profili — uygula kipi, kelime kuralı, taslağı dene, kaydet; Dene sekmesi
 * kayıtlı profille; gerçek model çağrısında kişisel veri modele ulaşmaz (maskele), engelle seçilince istek reddedilir.
 * Senaryo "Kurum varsayılanı" profilini kullanır (yeni kurumda izle kipinde, ilk okumada kurulur). */
import { expect, test, type Page } from "@playwright/test"

import { expectNoHorizontalScroll, snap } from "./support.ts"

const SAMPLE = "Proje Kartal için TC 10000000146, tel 0532 123 45 67, müşteri no 12345678902"
// Sağlaması tutmayan 11 haneli numara (müşteri no) maskelenmez (ADR-025 › 1)
const MASKED = "[KEYWORD_REDACTED] için TC [TCKN_REDACTED], tel [TELEFON_REDACTED], müşteri no 12345678902"

/** Profil listesi: masaüstünde tablo, dar ekranda kart listesi (görünmeyen erişilebilirlik ağacında yok). */
const profileList = (page: Page) =>
  page.getByRole("table", { name: "Koruma profilleri" }).or(page.getByRole("list", { name: "Koruma profilleri" }))

/** Kurum varsayılanının düzenleyicisini açar (adreste `profile=`). */
async function editDefault(page: Page) {
  await page.goto("/guardrails?tab=profiles")
  // Satır (tablo) ya da kart (dar ekran): başka profil olsa da varsayılanınki
  const list = profileList(page)
  const own = list.getByRole("row").or(list.getByRole("listitem")).filter({ hasText: "Kurum varsayılanı" })
  await own.getByRole("button", { name: "Düzenle" }).click()
  await expect(page).toHaveURL(/[?&]profile=/)
  await expect(page.getByRole("heading", { name: "“Kurum varsayılanı” profilini düzenle" })).toBeVisible()
}

async function save(page: Page) {
  await page.getByRole("region", { name: "Kaydet" }).getByRole("button", { name: "Kaydet", exact: true }).click()
  await expect(page.getByText("“Kurum varsayılanı” kaydedildi.")).toBeVisible()
  await expect(page).not.toHaveURL(/[?&]profile=/)
}

/** Başlangıç durumu (masaüstü ve mobil aynı kiracıyı sırayla kullanır): kelime kuralı yok, TCKN maskele, izle kipi.
 * Senaryo ortada kırılsa da koşar; değişiklik yoksa kaydetmez. */
async function restore(page: Page) {
  await editDefault(page)
  const remove = page.getByRole("button", { name: "Gizli proje kuralını sil" })
  if (await remove.count()) await remove.click()
  await page.getByRole("combobox", { name: "T.C. kimlik numarası eylemi" }).selectOption("mask")
  await page.getByRole("radio", { name: /^İzle/ }).check()
  const submit = page.getByRole("region", { name: "Kaydet" }).getByRole("button", { name: "Kaydet", exact: true })
  if (await submit.isEnabled()) await save(page)
  await page.goto("/guardrails?tab=profiles")
  await expect(profileList(page).getByText("İzle", { exact: true })).toBeVisible()
}

test("koruma: varsayılan profil uygula + kelime kuralı → taslağı dene → kaydet → Dene → canlı maskeleme ve engel", async ({
  page,
}, info) => {
  test.setTimeout(180_000)

  await page.goto("/guardrails")
  await expect(page.getByRole("heading", { name: "Koruma", level: 1 })).toBeVisible()
  for (const name of ["Profiller", "Taban", "Dene", "Etkinlik"])
    await expect(page.getByRole("tab", { name, exact: true })).toBeVisible()
  await expect(profileList(page)).toContainText("Kurum varsayılanı")
  await expect(profileList(page).getByText("İzle", { exact: true })).toBeVisible()

  await editDefault(page)
  await expect(page.getByRole("combobox", { name: "T.C. kimlik numarası eylemi" })).toHaveValue("mask")
  await expect(page.getByRole("combobox", { name: "Araç plakası eylemi" })).toHaveValue("off")
  await page.getByRole("radio", { name: /^Uygula/ }).check()
  await page.getByLabel("Etiket", { exact: true }).fill("Gizli proje")
  await page.getByLabel("Kelime ya da ifade").fill("Proje Kartal")
  await page.getByRole("button", { name: "Ekle", exact: true }).click()
  await expect(page.getByRole("list", { name: "Kurallar" })).toContainText("Proje Kartal")

  // Taslağı dene: formdaki (kaydedilmemiş) ayarlarla
  const draft = page.getByRole("region", { name: "Bu taslağı dene" })
  await draft.getByLabel("İçerik").fill(SAMPLE)
  await draft.getByRole("button", { name: "Denetle" }).click()
  // Yalnızca maskeleyen kurallar eşleşir: metin güvenli sayılır, maskelenmiş hâli gösterilir
  await expect(draft.getByText("Güvenli", { exact: true })).toBeVisible()
  await expect(draft).toContainText(MASKED)
  await expectNoHorizontalScroll(page)
  await snap(page, info, "70-koruma")

  try {
    await save(page)
    await page.reload()
    await expect(profileList(page).getByText("Uygula", { exact: true })).toBeVisible()

    // Dene sekmesi: kayıtlı profille (adreste `tab=try`)
    await page.getByRole("tab", { name: "Dene", exact: true }).click()
    await expect(page).toHaveURL(/[?&]tab=try/)
    const tryTab = page.getByRole("region", { name: "Metni denetle" })
    await tryTab.getByLabel("İçerik").fill(SAMPLE)
    await tryTab.getByRole("button", { name: "Denetle" }).click()
    await expect(tryTab).toContainText(MASKED)
    await snap(page, info, "71-koruma-dene")

    // Canlı: genel asistanın cevabında kimlik numarası görünmez (Koruma Servisi, kurum varsayılanı)
    const ask = async (text: string) => {
      await page.goto("/chat?assistant=general") // her soru yeni sohbette: parametresiz /chat son sohbete döner
      const input = page.getByRole("textbox", { name: "Mesajın" })
      await input.fill(text)
      await input.press("Enter")
    }
    await ask("Şu metni aynen tekrar et: kimlik no 10000000146")
    await expect(page.getByRole("button", { name: "Beğendim" })).toBeVisible({ timeout: 120_000 })
    const answer = page.getByRole("list", { name: "Sohbet" }).locator("li").last()
    await expect(answer).not.toContainText("10000000146")

    // Engelle: istek modele hiç gitmez
    await editDefault(page)
    await page.getByRole("combobox", { name: "T.C. kimlik numarası eylemi" }).selectOption("block")
    await save(page)
    await ask("Kimlik numaram 10000000146")
    await expect(page.getByRole("alert")).toContainText(
      "Mesajın güvenlik kurallarına takıldı ve asistana gönderilmedi. Neden: Kişisel veri (TC kimlik numarası).",
      { timeout: 60_000 }
    )
  } finally {
    await restore(page)
  }
})
