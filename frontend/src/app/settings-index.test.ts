import { readFileSync } from "node:fs"
import { join } from "node:path"
import { describe, expect, it } from "vitest"

import { SETTINGS, SETTINGS_SECTIONS, fold, searchSettings } from "./settings-index"

const ids = (q: string, manager = true) => searchSettings(q, manager).map((e) => e.id)

describe("ayar dizini (MA)", () => {
  it("Türkçe büyük / küçük harf ve aksan duyarsız, sözcüklerin hepsi geçmeli", () => {
    expect(fold("İNTERNET Erişimi")).toBe("internet erisimi")
    expect(ids("kvkk")).toContain("guard-rules")
    expect(ids("KİŞİSEL veri")).toEqual(["guard-rules"])
    expect(ids("kisisel")).toContain("guard-rules")
    expect(ids("TARAYICI")).toEqual(expect.arrayContaining(["internet-access", "web-browser"]))
    expect(ids("browser domain")).toEqual(["internet-access"])
    expect(ids("sso")).toEqual(["enterprise-login"])
    expect(ids("  ")).toEqual([])
  })
  it("üye yönetici ayarlarını görmez", () => {
    expect(ids("sso", false)).toEqual([])
    expect(ids("kvkk", false)).toEqual(["my-memory", "guard-rules"])
    expect(ids("görev", false)).toEqual(expect.arrayContaining(["full-autonomy", "task-limits"]))
  })
  it("her girdi gerçek bir bölüme ya da sayfaya gider; kimlikler tekil", () => {
    const page = readFileSync(join(import.meta.dirname, "../routes/_app/settings.tsx"), "utf8")
    const panel = readFileSync(
      join(import.meta.dirname, "../features/sandbox/components/sandbox-domains-panel.tsx"),
      "utf8"
    )
    const guard = readFileSync(join(import.meta.dirname, "../routes/_app/guardrails.tsx"), "utf8")
    const sections = new Set<string>([...SETTINGS_SECTIONS.map((s) => s.id), "guard"])
    for (const e of SETTINGS) {
      expect(sections.has(e.section), e.id).toBe(true)
      if (!e.to) expect(page.includes(`id="${e.id}"`), e.id).toBe(true)
      // Koruma sayfasındakiler (bağlantı + çapa): kimlik o sayfada ya da internet erişimi panelinde
      if (e.to === "/guardrails")
        expect(guard.includes(`id="${e.id}"`) || panel.includes(`id="${e.id}"`), e.id).toBe(true)
    }
    expect(SETTINGS_SECTIONS.some((s) => (s.id as string) === "security")).toBe(false) // Koruma ayarlardan çıktı
    expect(new Set(SETTINGS.map((e) => e.id)).size).toBe(SETTINGS.length)
  })
})
