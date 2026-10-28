import { readFileSync } from "node:fs"
import { join } from "node:path"
import { describe, expect, it } from "vitest"

import { SETTINGS, SETTINGS_SECTIONS, fold, searchSettings } from "./settings-index"

const ids = (q: string, manager = true) => searchSettings(q, manager).map((e) => e.id)

describe("ayar dizini (MA)", () => {
  it("Türkçe büyük / küçük harf ve aksan duyarsız, sözcüklerin hepsi geçmeli", () => {
    expect(fold("İNTERNET Erişimi")).toBe("internet erisimi")
    expect(ids("kvkk")).toContain("koruma-kurallari")
    expect(ids("KİŞİSEL veri")).toEqual(["koruma-kurallari"])
    expect(ids("kisisel")).toContain("koruma-kurallari")
    expect(ids("TARAYICI")).toEqual(expect.arrayContaining(["internet-erisimi", "web-tarayicisi"]))
    expect(ids("browser domain")).toEqual(["internet-erisimi"])
    expect(ids("sso")).toEqual(["kurumsal-giris"])
    expect(ids("  ")).toEqual([])
  })
  it("üye yönetici ayarlarını görmez", () => {
    expect(ids("sso", false)).toEqual([])
    expect(ids("kvkk", false)).toEqual(["koruma-kurallari"])
    expect(ids("görev", false)).toEqual(expect.arrayContaining(["tam-otonomi", "gorev-sinirlari"]))
  })
  it("her girdi gerçek bir bölüme ya da sayfaya gider; kimlikler tekil", () => {
    const page = readFileSync(join(import.meta.dirname, "../routes/_app/ayarlar.tsx"), "utf8")
    const panel = readFileSync(
      join(import.meta.dirname, "../features/sandbox/components/sandbox-domains-panel.tsx"),
      "utf8"
    )
    const sections = new Set<string>(SETTINGS_SECTIONS.map((s) => s.id))
    for (const e of SETTINGS) {
      expect(sections.has(e.section), e.id).toBe(true)
      if (!e.to) expect(page.includes(`id="${e.id}"`) || panel.includes(`id="${e.id}"`), e.id).toBe(true)
    }
    expect(new Set(SETTINGS.map((e) => e.id)).size).toBe(SETTINGS.length)
  })
})
