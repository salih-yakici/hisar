import { describe, expect, it } from "vitest"

import { usageCsv } from "./csv"
import { formatChange, formatCompact, percentChange } from "./metrics"
import { rangeFor } from "./range"
import type { Usage } from "./types"

describe("kullanım yardımcıları", () => {
  it("aralık bugün dahil N gün", () => {
    expect(rangeFor("7d", new Date(2026, 9, 4))).toEqual({ start: "2026-09-28", end: "2026-10-04", days: 7 })
  })

  it("değişim yüzdesi ve biçim", () => {
    expect(percentChange(150, 100)).toBe(50)
    expect(percentChange(5, 0)).toBeNull()
    expect(formatChange(null)).toBe("yeni")
    expect(formatChange(-12)).toBe("-12%")
    expect(formatCompact(143_800)).toMatch(/143,8/)
  })

  it("CSV: ; ayraç, BOM, model sütunları", () => {
    const m = { requests: 2, failed: 0, prompt_tokens: 10, completion_tokens: 5, tokens: 15, spend: 0.5 }
    const u = {
      daily: [{ day: "2026-10-04", metrics: m, by_model: { strong: 2 } }],
    } as unknown as Usage
    const csv = usageCsv(u)
    expect(csv.startsWith("﻿tarih;istek")).toBe(true)
    expect(csv).toContain("2026-10-04;2;0;10;5;0,5000;2")
  })
})
