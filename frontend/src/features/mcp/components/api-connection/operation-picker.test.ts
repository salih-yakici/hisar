import { describe, expect, it } from "vitest"

import { operationKindValues } from "@/lib/api-types.gen"
import { KINDS, kindOptions } from "./operation-picker"

const byRank = [...operationKindValues].sort((a, b) => KINDS[a].rank - KINDS[b].rank)

describe("kindOptions › sınıf yalnızca yükseltilebilir (EN2 3i)", () => {
  it("rank'lar farklı", () => {
    expect(new Set(operationKindValues.map((kk) => KINDS[kk].rank)).size).toBe(operationKindValues.length)
  })

  it.each(operationKindValues)("%s: rank'ı küçük olmayan türler, rank sırasıyla", (kind) => {
    const expected = byRank.filter((kk) => KINDS[kk].rank >= KINDS[kind].rank)
    expect(kindOptions(kind)).toEqual(expected)
    expect(kindOptions(kind)[0]).toBe(kind)
  })

  it("en yüksek rank'lı tür yalnızca kendisini verir (−1 dilimi regresyonu)", () => {
    const top = byRank[byRank.length - 1]
    expect(kindOptions(top)).toEqual([top])
  })

  it("bilinen türlerin göreli sırası korunur", () => {
    const known = ["read", "write", "destructive"]
    expect(byRank.filter((kk) => known.includes(kk))).toEqual(known)
  })
})
