import { readFileSync } from "node:fs"
import { join } from "node:path"
import { describe, expect, it } from "vitest"

import { SETTINGS, SETTINGS_SECTIONS, fold, searchSettings, visibleSections } from "./settings-index"

// Sistem üye rolünün varsayılan izinleri (backend katalog, `_M`)
const MEMBER = [
  "conversations.chat.use",
  "studio.assistants.view",
  "knowledge.collections.view",
  "platform.catalog.view",
  "harness.tasks.create",
  "harness.memory.personal",
  "voice.use",
  "connections.links.own",
]
/** Dizindeki girdilerin istediği izinlerin hepsi: her şeyi gören hesap. */
const ALL = SETTINGS.flatMap((e) => (e.perm ? [e.perm] : []))
const ids = (q: string, perms: readonly string[] = ALL) => searchSettings(q, perms).map((e) => e.id)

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
  it("ayar izinle görünür (rol adı değil): üye yönetici ayarlarını görmez", () => {
    expect(ids("sso", MEMBER)).toEqual([])
    expect(ids("kvkk", MEMBER)).toEqual(["my-memory"])
    expect(ids("görev", MEMBER)).toEqual(expect.arrayContaining(["full-autonomy", "task-limits"]))
    expect(ids("sso", ["platform.sso.view"])).toEqual(["enterprise-login"]) // yalnızca o izni taşıyan kurum rolü
  })
  it("bölüm, içinde görünen ayar varsa görünür", () => {
    expect(visibleSections(MEMBER).map((s) => s.id)).toEqual(["memory", "tasks"])
    expect(visibleSections(ALL).map((s) => s.id)).toEqual(SETTINGS_SECTIONS.map((s) => s.id))
  })
  it("her girdi gerçek bir bölüme ya da sayfaya gider; kimlikler tekil", () => {
    const page = readFileSync(join(import.meta.dirname, "../routes/_app/-settings/settings-page.tsx"), "utf8")
    const panel = readFileSync(
      join(import.meta.dirname, "../features/sandbox/components/sandbox-domains-panel.tsx"),
      "utf8"
    )
    const guard = readFileSync(join(import.meta.dirname, "../routes/_app/-guardrails/guardrails-page.tsx"), "utf8")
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
