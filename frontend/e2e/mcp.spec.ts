/** 1.10.8 kabul ölçütü (ADR-021, ADR-040, ARC): demo MCP sunucusunu bağla → kurum içi katalog kartı otomatik onaylı →
 * okuma aracı açılır; yazma aracı yalnızca "onaylı yazma" grubunda → asistan formunda sistem ve o sistemin
 * yazma izni açılır. Araçlar LiteLLM üzerinden, çıkış vekilinden geçerek gerçekten okunur. Geliştirme ortamı gerekir:
 * MCP_DEV_HOSTS=mcp-demo, compose profili dev. */
import { expect, test } from "@playwright/test"

import { expectNoHorizontalScroll, snap } from "./support.ts"

test("mcp: bağla → onay → okuma + onaylı yazma aracı → asistana ver", async ({ page }, info) => {
  test.setTimeout(180_000)
  const name = `İK demo ${info.project.name}`

  // Yarıda kalmış önceki koşunun bağlantısı varsa kaldır (aynı ad ikinci kez bağlanamaz)
  const stale = (await (await page.request.get("/api/mcp/connections")).json()) as { id: string; name: string }[]
  for (const c of stale.filter((x) => x.name === name)) {
    await page.request.delete(`/api/mcp/connections/${c.id}`, { headers: { "X-Hisar-CSRF": "1" } })
  }

  await page.goto("/tools")
  await expect(page.getByRole("heading", { name: "Araçlar", level: 1 })).toBeVisible()
  // Araç ekle → "Hazır sistem": bağlanabilir sistemlerin listesi panelde
  await page.getByRole("button", { name: "Araç ekle" }).click()
  const adding = page.getByRole("dialog")
  await snap(page, info, "89-mcp-baglanti-ekle")
  await adding.getByRole("button", { name: /^Hazır sistem/ }).click()
  await expect(adding.getByRole("list", { name: "Hazır sistemler" })).toContainText("Kurum İK sistemi (demo)")
  await page.keyboard.press("Escape")
  await expect(adding).toBeHidden()
  // "Hazır sistemler" sekmesi (göz atma: arama, barındırma süzgeci, önizleme) → form
  await page.getByRole("tab", { name: "Hazır sistemler" }).click()
  await expect(page).toHaveURL(/tab=catalog/)
  const systems = page.getByRole("list", { name: "Hazır sistemler" })
  await page.getByRole("radiogroup", { name: "Barındırma" }).getByRole("radio", { name: "Bulut" }).click()
  await expect(systems.getByRole("button", { name: /GitHub/ })).toBeVisible()
  await expect(systems.getByRole("button", { name: /Jira Data Center/ })).toHaveCount(0)
  await page.getByRole("radiogroup", { name: "Barındırma" }).getByRole("radio", { name: "Tümü" }).click()
  await page.getByRole("searchbox", { name: "Sistem ara" }).fill("İK")
  await expectNoHorizontalScroll(page)
  await snap(page, info, "90-mcp-hazir-sistemler")

  await systems.getByRole("button", { name: /Kurum İK sistemi \(demo\)/ }).click()
  await page.getByRole("dialog").getByRole("button", { name: "Bağla", exact: true }).click()
  const dialog = page.getByRole("dialog")
  await dialog.getByLabel("Bağlantı adı").fill(name)
  await dialog.getByLabel("Belirteç").fill("demo-anahtar") // demo sunucusunun sabit test belirteci (infra/mcp-demo)
  await dialog.getByRole("button", { name: "Bağlantı başvurusu yap" }).click()
  // Katalogdaki kurum içi kart ulaşılabilirse hemen onaylı (ADR-021 eki): operatör kuyruğuna düşmez
  await expect(page.getByText("Bağlandı.", { exact: false })).toBeVisible()
  await expect(page).toHaveURL(/tab=connections/)
  const row = page.getByRole("list", { name: "Bağladıkların" }).locator("li").filter({ hasText: name })
  await expect(row).toContainText("Hazır sistem")

  // Satır ayrıntı panelini açar; "İşlemleri düzenle" yalnızca onaylı bağlantıda
  await row.getByRole("button").click()
  const panel = page.getByRole("dialog", { name, exact: true })
  await panel.getByRole("button", { name: "İşlemleri düzenle" }).click()
  const tools = page.getByRole("dialog", { name: `${name} araçları` })
  const read = tools.getByRole("listitem").filter({ hasText: "izin_bakiyesi" })
  const write = tools.getByRole("listitem").filter({ hasText: "izin_talebi_olustur" })
  await expect(read).toContainText("Okuma")
  await expect(write).toContainText("Yazma · onaylı")
  await expect(tools.getByRole("group", { name: "Onaylı yazma araçları" })).toContainText("kendiliğinden çalıştırmaz")
  await read.getByRole("checkbox").check()
  await write.getByRole("checkbox").check() // ANAYASA §7.8: her çağrı kullanıcı onayıyla (ADR-040)
  await snap(page, info, "91-mcp-araclar")
  await tools.getByRole("button", { name: "Araçları kaydet" }).click()
  await expect(page.getByText("Araçlar güncellendi.")).toBeVisible()
  await expect(panel.getByRole("listitem").filter({ hasText: "izin_bakiyesi" })).toContainText("Okuma")
  await expect(panel.getByRole("listitem").filter({ hasText: "izin_talebi_olustur" })).toContainText("Yazma · onaylı")

  // Asistan formu: sistem açılır, yazma izni sistem başına
  const created = await page.request.post("/api/assistants", {
    data: { template_slug: "general-document", name: `MCP asistan ${info.project.name}` },
    headers: { "X-Hisar-CSRF": "1" },
  })
  const assistant = (await created.json()) as { id: string }
  await page.goto(`/assistants/${assistant.id}?step=capabilities`)
  await page.getByRole("switch", { name, exact: true }).click()
  const summary = page.getByRole("complementary", { name: "Özet" })
  await expect(summary).toContainText("Yalnızca okur")
  const writeSwitch = page.getByRole("switch", { name: `${name}: yazma işlemlerine izin ver` })
  await expect(writeSwitch).not.toBeChecked() // varsayılan kapalı
  await writeSwitch.click()
  await expect(summary).toContainText("Okur, onayla yazar")
  await expectNoHorizontalScroll(page)
  await page.getByRole("button", { name: "Taslağı şimdi kaydet" }).click()
  await expect(page.getByText("Taslak kayıtlı.")).toBeVisible()

  // Temizlik: bağlantı silinir (LiteLLM sunucusu ve takım izni de kalkar)
  await page.goto("/tools")
  await row.getByRole("button").click()
  await panel.getByRole("button", { name: "Sil", exact: true }).click()
  await page.getByRole("alertdialog").getByRole("button", { name: "Bağlantıyı sil" }).click()
  await expect(page.getByText(`“${name}” bağlantısı silindi.`)).toBeVisible()
})
