/** 1.6 + 1.10.4 kabul ölçütü: katalogdan hızlı oluştur; adım adım formla özelleştir → düzenle → sil. */
import { expect, test } from "@playwright/test"

import { expectNoHorizontalScroll, snap } from "./support.ts"

test("asistan: adım adım oluştur (skill + model) → yayınla → düzenle → yeni sürüm → geri dön → listede → sil", async ({
  page,
}, info) => {
  const name = `E2E asistan ${info.project.name} ${Date.now().toString(36)}`
  const next = () => page.getByRole("button", { name: "İleri" }).click()
  const publish = async (note: string) => {
    await page.getByRole("button", { name: "Yayınla", exact: true }).click()
    const dialog = page.getByRole("dialog", { name: "Taslağı yayınla" })
    await dialog.getByLabel("Sürüm notu").fill(note)
    await dialog.getByRole("button", { name: "Yayınla" }).click()
    await expect(dialog).toBeHidden()
  }

  // Katalog (SGT): vitrinde tek hazır asistan + "Yakında" kartı; karta tıklayınca sağdan ayrıntı paneli
  await page.goto("/assistants/catalog")
  await expect(page.getByRole("heading", { name: "Katalog" })).toBeVisible()
  const ready = page.getByRole("list", { name: "Hazır asistanlar" })
  await expect(ready.getByRole("button")).toHaveCount(1)
  await expect(ready.getByText("Yakında", { exact: true })).toBeVisible()
  await expect(ready.getByText("Doküman asistanı")).toHaveCount(0) // vitrinde değil (listed: false)
  await ready.getByRole("button", { name: /Zafiyet etki analizi/ }).click()
  const panel = page.getByRole("dialog", { name: "Zafiyet etki analizi" })
  await expect(panel.getByRole("heading", { name: "Nasıl çalışır" })).toBeVisible()
  await expect(
    panel.getByRole("link", { name: "Zafiyet etki analizi şablonunu adım adım özelleştir" })
  ).toHaveAttribute("href", "/assistants/new?template=vulnerability-impact-analysis")
  await expectNoHorizontalScroll(page)
  await snap(page, info, "50-katalog")
  // "Bu şablonla başla": ad + koleksiyonla hızlı oluşturma penceresi (oluşturmadan kapatılır)
  await panel.getByRole("button", { name: "Zafiyet etki analizi şablonuyla başla" }).click()
  await expect(page.getByLabel("Asistanın adı")).toHaveValue("Zafiyet etki analizi")
  await expect(page.getByRole("button", { name: "Asistanı oluştur" })).toBeVisible()
  await page.keyboard.press("Escape")
  await expect(page.getByRole("button", { name: "Asistanı oluştur" })).toBeHidden()

  // ① Temel: vitrinde olmayan şablon derin bağlantıyla (?template=) önceden seçili, Enter bir sonraki adıma geçer
  await page.goto("/assistants/new?template=general-document")
  await expect(page.getByRole("heading", { name: "Yeni asistan", level: 1 })).toBeVisible()
  await expect(page.getByText("Doküman asistanı şablonu", { exact: true })).toBeVisible() // başlangıç özeti
  await page.getByLabel("Asistanın adı").fill(name)
  await page.getByLabel("Asistanın adı").press("Enter")
  await expect(page).toHaveURL(/step=knowledge/)

  // ② Bilgi tabanı boş geçilebilir · ③ Yetenekler: skill ekle
  await next()
  await expect(page).toHaveURL(/step=capabilities/)
  // Skill'ler kapalı başlar: başlığa tıklayınca seçenekler açılır
  await expect(page.getByRole("checkbox", { name: /Kısa ve doğrudan/ })).toBeHidden()
  await page.getByRole("button", { name: /^Skill'ler/ }).click()
  await page.getByRole("checkbox", { name: /Kısa ve doğrudan/ }).check()
  await expect(page.getByRole("complementary", { name: "Özet" })).toContainText("Kısa ve doğrudan")
  await expectNoHorizontalScroll(page)
  await snap(page, info, "51-asistan-yetenek")

  // ④ Davranış: model · ⑤ Değerlendir · ⑥ Dene → oluştur
  await next()
  await page.getByLabel("Model", { exact: true }).selectOption("medium")
  await expect(page.getByLabel("Talimat (sistem promptu)")).toHaveValue(/Türkçe cevap veren/)
  await next()
  await next()
  await expect(page).toHaveURL(/step=try/)
  await page.getByRole("button", { name: "Taslak olarak oluştur" }).click()
  await expect(page.getByRole("heading", { name, level: 1 })).toBeVisible()
  await expect(page.getByText(`“${name}” taslak olarak oluşturuldu; dene ve yayınla.`)).toBeVisible()
  // Yaşam döngüsü (ADR-043): taslak kanallara kapalı, yayınla → v1
  await expect(page.getByText("Yayınlanmadı", { exact: true })).toBeVisible()
  await page.getByRole("tab", { name: "API ile kullan" }).click()
  await expect(page.getByLabel("model", { exact: true })).toContainText("assistant:e2e-asistan-")
  await expect(page.getByText("Asistan yayınlanana kadar bu ad API'de çalışmaz.")).toBeVisible()
  await publish("İlk sürüm")
  await expect(page.getByText("Yayında: v1")).toBeVisible()
  await expect(page.getByText(/Bu ad yayındaki sürümü \(v1\) çalıştırır/)).toBeVisible()

  // Düzenle: kaydedilmemiş değişiklik dene adımında taslakla çalışır
  await page.getByRole("button", { name: "Davranış" }).click()
  await expect(page.getByLabel("Model", { exact: true })).toHaveValue("medium") // oluştururken kaydedildi
  await page.getByLabel("Çıktı biçimi").selectOption("text")
  await expect(page.getByText("Kaydedilmemiş değişiklik var.")).toBeVisible()
  await page.getByRole("button", { name: "Dene ve yayınla" }).click()
  await expect(page.getByText(/Kaydedilmemiş değişiklik var: önizleme/)).toBeVisible()
  await expect(page.getByRole("tab", { name: "Önizleme" })).toHaveAttribute("aria-selected", "true")
  await expect(page.getByText(/kurumunun harcamasına yazılır/)).toBeVisible()
  await expectNoHorizontalScroll(page)
  await snap(page, info, "52-asistan-dene")
  await expect(page.getByRole("button", { name: "Yayınla", exact: true })).toBeDisabled() // önce taslağı kaydet
  await page.getByRole("button", { name: "Taslağı kaydet" }).click()
  await expect(page.getByText(`“${name}” taslağı kaydedildi; yayınlayınca kanallara geçer.`)).toBeVisible()
  await expect(page.getByText("Taslak kayıtlı.")).toBeVisible()
  await expect(page.getByText("Yayınlanmamış değişiklik var")).toBeVisible()

  // Yeni sürüm: pencere farkı gösterir (çıktı biçimi), not zorunlu
  await page.getByRole("button", { name: "Yayınla", exact: true }).click()
  const dialog = page.getByRole("dialog", { name: "Taslağı yayınla" })
  await expect(dialog).toContainText("Çıktı biçimi")
  await expect(dialog.getByRole("button", { name: "Yayınla" })).toBeDisabled()
  await snap(page, info, "52b-asistan-yayin")
  await dialog.getByLabel("Sürüm notu").fill("Düz metin")
  await dialog.getByRole("button", { name: "Yayınla" }).click()
  await expect(page.getByText("Yayında: v2")).toBeVisible()

  // Sürümler: v1'e dön → v3 olarak yayında, taslak eşitlenir
  await page.getByRole("tab", { name: "Sürümler" }).click()
  await expect(page.getByRole("list", { name: "Sürümler" }).getByRole("button")).toHaveCount(2)
  await expect(page.getByRole("heading", { name: "v1 → şimdiki taslak" })).toBeVisible()
  await expectNoHorizontalScroll(page)
  await snap(page, info, "52c-asistan-surumler")
  await page.getByRole("button", { name: "Bu sürüme dön" }).click()
  await page.getByRole("button", { name: "Evet, geri yükle" }).click()
  await expect(page.getByText("v1 geri yüklendi; v3 olarak yayında.")).toBeVisible()
  await expect(page.getByText("Yayında: v3")).toBeVisible()

  // Liste
  await page.getByRole("link", { name: "Asistanlar" }).first().click()
  const card = page.locator("main ul > li").filter({ hasText: name }) // bildirimler (sonner) de li
  await expect(card).toContainText("Doküman asistanı")
  await expect(card).toContainText("v3")
  await snap(page, info, "53-asistanlar")

  // Sil (kayıt kalıcı mı önce bak)
  await card.getByRole("link", { name }).click()
  await page.getByRole("button", { name: "Yetenekler" }).click()
  await page.getByRole("button", { name: /^Skill'ler/ }).click()
  await expect(page.getByRole("checkbox", { name: /Kısa ve doğrudan/ })).toBeChecked()
  // Arşivle (AR): hiçbir kanalda çalışmaz, listeden gizlenir, "Arşivdekileri göster" ile görünür; kalıcı silme arşivden
  await page.getByRole("button", { name: "Arşivle" }).click()
  const archiveDialog = page.getByRole("alertdialog")
  await expect(archiveDialog).toContainText("hiçbir yerde çalışmaz")
  await snap(page, info, "53b-arsivle")
  await archiveDialog.getByRole("button", { name: "Arşivle" }).click()
  await expect(page.getByRole("status").filter({ hasText: "Bu asistan arşivde" })).toBeVisible()
  await page.goto("/assistants")
  await expect(page.locator("main ul > li").filter({ hasText: name })).toHaveCount(0)
  await page.getByLabel(/Arşivdekileri göster/).check()
  const archived = page.locator("main ul > li").filter({ hasText: name })
  await expect(archived).toContainText("Arşivde")
  await snap(page, info, "53c-arsiv-listesi")
  await archived.getByRole("link", { name }).click()
  await page.getByRole("button", { name: "Kalıcı sil" }).click()
  await page.getByRole("alertdialog").getByRole("button", { name: "Kalıcı olarak sil" }).click()
  await expect(page).toHaveURL(/\/assistants$/)
  await expect(page.locator("main ul > li").filter({ hasText: name })).toHaveCount(0)
})

test("yeni asistan: tek ekran (Sıfırdan başla + hazır asistanlar) → panelde tek eylem → sihirbaz; gizli şablon ?template=; sıfırdan", async ({
  page,
}, info) => {
  await page.goto("/assistants/new")
  await expect(page.getByRole("heading", { name: "Hazır asistanla başla" })).toBeVisible()
  await expect(page.getByRole("button", { name: /Sıfırdan başla/ })).toBeVisible()
  const list = page.getByRole("list", { name: "Hazır asistanlar" })
  await expect(list.getByRole("button")).toHaveCount(1)
  await expect(list.getByText("Yakında", { exact: true })).toBeVisible()
  await expect(page.getByRole("searchbox", { name: "Şablonlarda ara" })).toHaveCount(0) // ≤ 6 şablonda araç çubuğu yok
  await expectNoHorizontalScroll(page)
  await snap(page, info, "48-yeni-baslangic")

  await list.getByRole("button", { name: /Zafiyet etki analizi/ }).click() // ayrıntı paneli sağdan açılır
  const panel = page.getByRole("dialog", { name: "Zafiyet etki analizi" })
  await expect(panel.getByRole("heading", { name: "Nasıl çalışır" })).toBeVisible()
  const actions = panel.getByRole("button").filter({ hasNotText: "Kapat" })
  await expect(actions).toHaveCount(1) // tek eylem
  await expect(actions).toHaveText("Bu şablonla devam et")
  await expectNoHorizontalScroll(page)
  await snap(page, info, "49-sablon-sec")
  await actions.click()
  await expect(page).toHaveURL(/template=vulnerability-impact-analysis/)
  await expect(page.getByText("Zafiyet etki analizi şablonu", { exact: true })).toBeVisible()
  await expect(page.getByLabel("Asistanın adı")).toHaveValue("Zafiyet etki analizi")

  // Gizli şablon (listed: false) vitrinde yok ama derin bağlantı çalışır
  await page.goto("/assistants/new?template=hr-policy")
  await expect(page.getByText("İK politika asistanı şablonu", { exact: true })).toBeVisible()
  await expect(page.getByLabel("Asistanın adı")).toHaveValue("İK politika asistanı")

  // Başlangıcı değiştir → aynı tek ekran → sıfırdan
  await page.getByRole("button", { name: "Değiştir" }).click()
  await expect(page.getByRole("heading", { name: "Hazır asistanla başla" })).toBeVisible()
  await page.getByRole("button", { name: /Sıfırdan başla/ }).click()
  await expect(page).toHaveURL(/from=blank/)
  await expect(page.getByText("Sıfırdan (boş asistan)", { exact: true })).toBeVisible()
  await expect(page.getByLabel("Asistanın adı")).toHaveValue("")
})
