import { describe, expect, it } from "vitest"

import { RULE_KIND, RULE_KINDS, checkRule, sameInput, templateExample, toInput } from "@/features/guardrails/schemas"
import { guardrailCustomRuleIOKindValues } from "@/lib/api-types.gen"
import { translate } from "@/lib/i18n"
import type { Guardrails } from "@/features/guardrails/types"

const G: Guardrails = {
  enabled: true,
  scan_output: false,
  scan_documents: true,
  entities: [
    {
      slug: "tckn",
      name: "TCKN",
      label: "TCKN",
      description: "",
      default_enabled: true,
      enabled: true,
      action: "MASK",
    },
    {
      slug: "iban",
      name: "IBAN",
      label: "IBAN",
      description: "",
      default_enabled: true,
      enabled: false,
      action: "BLOCK",
    },
  ],
  custom: [{ kind: "keyword", label: "Gizli", value: "Proje Kartal", action: "MASK" }],
  pack: { name: "KVKK", version: 1, description: "" },
  applied_at: null,
  max_rules: 30,
}

describe("koruma formu", () => {
  it("sunucu yanıtı kaydetme gövdesine döner ve kirlilik sırayı umursamaz", () => {
    const input = toInput(G)
    expect(input.entities).toEqual({
      tckn: { enabled: true, action: "MASK" },
      iban: { enabled: false, action: "BLOCK" },
    })
    const reordered = { ...input, entities: { iban: input.entities!.iban, tckn: input.entities!.tckn } }
    expect(sameInput(input, reordered)).toBe(true)
    expect(sameInput(input, { ...input, scan_output: true })).toBe(false)
  })

  it("kuralı sadeleştirir ve sunucu kurallarıyla doğrular", () => {
    expect(checkRule({ kind: "pattern", label: " Proje  kodu ", value: " PRJ-#### ", action: "MASK" }, [])).toEqual({
      rule: { kind: "pattern", label: "Proje kodu", value: "PRJ-####", action: "MASK" },
    })
    expect(checkRule({ kind: "pattern", label: "Kod", value: "PRJ", action: "MASK" }, [])).toHaveProperty("error")
    expect(checkRule({ kind: "keyword", label: "Gizli", value: "pro*je", action: "MASK" }, [])).toHaveProperty("error")
    expect(checkRule({ kind: "keyword", label: "x", value: "proje", action: "MASK" }, [])).toHaveProperty("error")
    expect(checkRule({ kind: "keyword", label: "Başka", value: "PROJE KARTAL", action: "BLOCK" }, G.custom)).toEqual({
      error: { key: "Bu kural zaten ekli." },
    })
  })

  it("kalıp örneği", () => {
    expect(templateExample("SN-??-###")).toBe("SN-AA-777")
  })
})

describe("özel kural türleri (EN2 3i)", () => {
  it("tür düğmeleri üretilen kümeden; her türün satırı var", () => {
    expect(new Set(RULE_KINDS)).toEqual(new Set(guardrailCustomRuleIOKindValues))
    for (const kind of RULE_KINDS) expect(RULE_KIND[kind]).toBeDefined()
  })

  it("bilinen türlerin göreli sırası korunur", () => {
    expect(RULE_KINDS.filter((kind) => kind === "keyword" || kind === "pattern")).toEqual(["keyword", "pattern"])
  })

  it("doğrulama tür satırından: değer sınırı satırın maxLength'i (bilinen türler)", () => {
    const fill = { keyword: (n: number) => "a".repeat(n), pattern: (n: number) => `#${"A".repeat(n - 1)}` }
    for (const kind of ["keyword", "pattern"] as const) {
      const { maxLength } = RULE_KIND[kind]
      const rule = (value: string) => checkRule({ kind, label: "Etiket", value, action: "MASK" }, [])
      expect(rule(fill[kind](maxLength))).toHaveProperty("rule")
      expect(rule(fill[kind](maxLength + 1))).toHaveProperty("error")
    }
  })

  it("iletiler aynı; sınır sayısı tür satırından yer tutucuya", () => {
    const shown = (kind: "keyword" | "pattern", value: string) => {
      const checked = checkRule({ kind, label: "Etiket", value, action: "MASK" }, [])
      return "error" in checked ? translate(checked.error.key, checked.error.values) : null
    }
    const range = (kind: "keyword" | "pattern") => `${RULE_KIND[kind].minLength}–${RULE_KIND[kind].maxLength}`
    expect(shown("keyword", "a")).toBe(`Kelime ya da ifade ${range("keyword")} karakter olmalı.`)
    expect(shown("keyword", "pro*je")).toBe("Kelime * içeremez.")
    expect(shown("pattern", "AB")).toBe(`Kalıp ${range("pattern")} karakter olmalı.`)
    expect(shown("pattern", "ABC")).toBe("Kalıpta en az bir # (rakam) ya da ? (harf) olmalı.")
  })

  it("alt sınır da tür satırından", () => {
    const fill = { keyword: (n: number) => "a".repeat(n), pattern: (n: number) => `#${"A".repeat(n - 1)}` }
    for (const kind of ["keyword", "pattern"] as const) {
      const { minLength } = RULE_KIND[kind]
      const rule = (value: string) => checkRule({ kind, label: "Etiket", value, action: "MASK" }, [])
      expect(rule(fill[kind](minLength))).toHaveProperty("rule")
      expect(rule(fill[kind](minLength - 1))).toHaveProperty("error")
    }
  })
})
