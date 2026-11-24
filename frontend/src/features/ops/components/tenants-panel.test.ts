import { describe, expect, it } from "vitest"

import { tenantStatusValues } from "@/lib/ops-api-types.gen"
import { STATUS } from "../status"
import { FILTERS } from "./tenants-panel"

describe("TenantsPanel › durum süzgeci (EN2 3i)", () => {
  const [all, ...statuses] = FILTERS

  it("ilk seçenek Tümü; kalanlar üretilen kümeyle aynı küme", () => {
    expect(all).toBe("")
    expect(new Set(statuses)).toEqual(new Set(tenantStatusValues))
    expect(statuses).toHaveLength(tenantStatusValues.length)
  })

  it("sıra STATUS rank'ına göre; rank'lar farklı ve artan", () => {
    const ranks = statuses.map((s) => (s ? STATUS[s].rank : Number.NaN))
    expect(new Set(ranks).size).toBe(ranks.length)
    expect(ranks.every((r, i) => i === 0 || r > ranks[i - 1])).toBe(true)
  })

  it("bilinen durumların göreli sırası korunur", () => {
    const known = ["active", "suspended", "pending_approval", "provisioning", "rejected"]
    expect(statuses.filter((s) => known.includes(s))).toEqual(known)
  })
})
