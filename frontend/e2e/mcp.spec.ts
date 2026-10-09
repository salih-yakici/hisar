/** 1.10.8 kabul ölçütü (ADR-021, ADR-040): demo MCP sunucusunu bağla → kurum içi katalog kartı otomatik onaylı →
 * okuma aracı açılır; yazma aracı yalnızca "onaylı yazma" grubunda → asistan formunda bağlı sistem ve onaylı yazma
 * seçilir. Araçlar LiteLLM üzerinden, çıkış vekilinden geçerek gerçekten okunur. Geliştirme ortamı gerekir:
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

  await page.goto("/mcp")
  await expect(page.getByRole("heading", { name: "MCP bağlantıları", level: 1 })).toBeVisible()
  await expect(page.getByText("Veri dışarı çıkar: sorular ve araç sonuçları GitHub hizmetine gider.")).toBeVisible()
  await expectNoHorizontalScroll(page)
  await snap(page, info, "90-mcp-marketplace")

  await page.getByRole("button", { name: "Kurum İK sistemi (demo) bağla" }).click()
  const dialog = page.getByRole("dialog")
  await dialog.getByLabel("Bağlantı adı").fill(name)
  await dialog.getByLabel("Belirteç").fill("demo-anahtar") // demo sunucusunun sabit test belirteci (infra/mcp-demo)
  await dialog.getByRole("button", { name: "Bağlantı başvurusu yap" }).click()
  // Katalogdaki kurum içi kart ulaşılabilirse hemen onaylı (ADR-021 eki): operatör kuyruğuna düşmez
  await expect(page.getByText("Bağlandı.", { exact: false })).toBeVisible()
  await expect(page).toHaveURL(/sekme=baglantilar/)
  const row = page.getByRole("list", { name: "Bağlantılar" }).locator("li").filter({ hasText: name })
  await expect(row).toContainText("Onaylandı")

  await row.getByRole("button", { name: `${name} araçları` }).click()
  const tools = page.getByRole("dialog")
  const read = tools.getByRole("listitem").filter({ hasText: "izin_bakiyesi" })
  const write = tools.getByRole("listitem").filter({ hasText: "izin_talebi_olustur" })
  await expect(read).toContainText("Okuma")
  await expect(write).toContainText("Yazma · onaylı")
  await expect(tools.getByRole("group", { name: "Onaylı yazma araçları" })).toContainText("kendiliğinden çalıştırmaz")
  await read.getByRole("checkbox").check()
  await write.getByRole("checkbox").check() // kural 5: her çağrı kullanıcı onayıyla (ADR-040)
  await snap(page, info, "91-mcp-araclar")
  await tools.getByRole("button", { name: "Araçları kaydet" }).click()
  await expect(page.getByText("Araçlar güncellendi.")).toBeVisible()
  await expect(row).toContainText("Açık araçlar: izin_bakiyesi · Onaylı yazma: izin_talebi_olustur")

  // Asistan formu: bağlı sistem seçilebilir
  const created = await page.request.post("/api/assistants", {
    data: { template_slug: "genel-dokuman", name: `MCP asistan ${info.project.name}` },
    headers: { "X-Hisar-CSRF": "1" },
  })
  const assistant = (await created.json()) as { id: string }
  await page.goto(`/asistanlar/${assistant.id}?adim=yetenek`)
  await page.getByRole("button", { name: /^Bağlı sistemler \(MCP\)/ }).click()
  await page.getByRole("checkbox", { name: new RegExp(name) }).check()
  const writeSwitch = page.getByRole("switch", { name: "Onaylı yazma" })
  await expect(writeSwitch).not.toBeChecked() // varsayılan kapalı
  await writeSwitch.click()
  await expect(page.getByRole("complementary", { name: "Özet" })).toContainText("Onaylı yazma")
  await expectNoHorizontalScroll(page)
  await page.getByRole("button", { name: "Şimdi kaydet" }).click()
  await expect(page.getByText("Tüm değişiklikler kayıtlı.")).toBeVisible()

  // Temizlik: bağlantı silinir (LiteLLM sunucusu ve takım izni de kalkar)
  await page.goto("/mcp?sekme=baglantilar")
  await page.getByRole("button", { name: `${name} bağlantısını sil` }).click()
  await page.getByRole("alertdialog").getByRole("button", { name: "Bağlantıyı sil" }).click()
  await expect(page.getByText(`“${name}” bağlantısı silindi.`)).toBeVisible()
})
