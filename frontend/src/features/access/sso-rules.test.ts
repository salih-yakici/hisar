import { describe, expect, it } from "vitest"

import { cleanRules, ruleProblem, rulesKey } from "./sso-rules"

const rule = (...pairs: [string, string][]) => ({ conditions: pairs.map(([claim, value]) => ({ claim, value })) })

describe("SSO kuralı (YT3 K5)", () => {
  it("boşluk atılır, boş koşul ve koşulsuz kural düşer", () => {
    expect(cleanRules([rule([" department ", " Finans "], ["", ""]), rule(["", ""])])).toEqual([
      rule(["department", "Finans"]),
    ])
  })

  it("sıra önemsiz karşılaştırılır", () => {
    const a = [rule(["title", "Müdür"], ["office", "İstanbul"]), rule(["groups", "X"])]
    const b = [rule(["groups", "X"]), rule(["office", "İstanbul"], ["title", "Müdür"])]
    expect(rulesKey(a)).toBe(rulesKey(b))
  })

  it("yarım koşul ve sınır aşımı kaydı engeller", () => {
    expect(ruleProblem([rule(["department", ""])], 20, 5)).toMatch(/hem öznitelik hem değer/)
    expect(ruleProblem([rule(["a", "1"]), rule(["b", "2"])], 1, 5)).toMatch(/Kural sayısı/)
    expect(ruleProblem([rule(["a", "1"], ["b", "2"])], 5, 1)).toMatch(/koşul sayısı/)
    expect(ruleProblem([rule(["department", "Finans*"])], 5, 5)).toBeNull()
  })
})
