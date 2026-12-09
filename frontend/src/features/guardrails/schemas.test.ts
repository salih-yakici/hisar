import { describe, expect, it } from "vitest"

import { RULE_KIND, RULE_KINDS, checkRule, templateExample } from "@/features/guardrails/schemas"
import { guardCustomRuleIOKindValues } from "@/lib/api-types.gen"
import { translate } from "@/lib/i18n"
import type { GuardCustomRule } from "@/features/guardrails/types"

const CUSTOM: GuardCustomRule[] = [{ kind: "keyword", label: "Gizli", value: "Proje Kartal", action: "mask" }]

describe("koruma formu", () => {
  it("kuralı sadeleştirir ve sunucu kurallarıyla doğrular", () => {
    expect(checkRule({ kind: "pattern", label: " Proje  kodu ", value: " PRJ-#### ", action: "mask" }, [])).toEqual({
      rule: { kind: "pattern", label: "Proje kodu", value: "PRJ-####", action: "mask" },
    })
    expect(checkRule({ kind: "pattern", label: "Kod", value: "PRJ", action: "mask" }, [])).toHaveProperty("error")
    expect(checkRule({ kind: "keyword", label: "Gizli", value: "pro*je", action: "mask" }, [])).toHaveProperty("error")
    expect(checkRule({ kind: "keyword", label: "x", value: "proje", action: "mask" }, [])).toHaveProperty("error")
    expect(checkRule({ kind: "keyword", label: "Başka", value: "PROJE KARTAL", action: "block" }, CUSTOM)).toEqual({
      error: { key: "Bu kural zaten ekli." },
    })
  })

  it("kalıp örneği", () => {
    expect(templateExample("SN-??-###")).toBe("SN-AA-777")
  })
})

describe("özel kural türleri (EN2 3i)", () => {
  it("tür düğmeleri üretilen kümeden; her türün satırı var", () => {
    expect(new Set(RULE_KINDS)).toEqual(new Set(guardCustomRuleIOKindValues))
    for (const kind of RULE_KINDS) expect(RULE_KIND[kind]).toBeDefined()
  })

  it("bilinen türlerin göreli sırası korunur", () => {
    expect(RULE_KINDS.filter((kind) => kind === "keyword" || kind === "pattern")).toEqual(["keyword", "pattern"])
  })

  it("doğrulama tür satırından: değer sınırı satırın maxLength'i (bilinen türler)", () => {
    const fill = { keyword: (n: number) => "a".repeat(n), pattern: (n: number) => `#${"A".repeat(n - 1)}` }
    for (const kind of ["keyword", "pattern"] as const) {
      const { maxLength } = RULE_KIND[kind]
      const rule = (value: string) => checkRule({ kind, label: "Etiket", value, action: "mask" }, [])
      expect(rule(fill[kind](maxLength))).toHaveProperty("rule")
      expect(rule(fill[kind](maxLength + 1))).toHaveProperty("error")
    }
  })

  it("iletiler aynı; sınır sayısı tür satırından yer tutucuya", () => {
    const shown = (kind: "keyword" | "pattern", value: string) => {
      const checked = checkRule({ kind, label: "Etiket", value, action: "mask" }, [])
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
      const rule = (value: string) => checkRule({ kind, label: "Etiket", value, action: "mask" }, [])
      expect(rule(fill[kind](minLength))).toHaveProperty("rule")
      expect(rule(fill[kind](minLength - 1))).toHaveProperty("error")
    }
  })
})
