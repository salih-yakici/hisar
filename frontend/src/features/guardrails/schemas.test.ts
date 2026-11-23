import { describe, expect, it } from "vitest"

import { checkRule, sameInput, templateExample, toInput } from "@/features/guardrails/schemas"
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
      error: "Bu kural zaten ekli.",
    })
  })

  it("kalıp örneği", () => {
    expect(templateExample("SN-??-###")).toBe("SN-AA-777")
  })
})
