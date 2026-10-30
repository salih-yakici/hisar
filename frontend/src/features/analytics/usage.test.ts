import { describe, expect, it } from "vitest"

import { usageCsv } from "./csv"
import { levels, summary, weeks } from "./heatmap"
import { formatChange, formatCompact, percentChange } from "./metrics"
import { rangeFor } from "./range"
import type { Usage } from "./types"

const day = (d: string, v: number) => ({ day: d, value: v })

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

  it("ısı haritası: Pazartesi hizalı, sıfır gün seviye 0, çeyrek dilim seviyeleri", () => {
    const grid = weeks([day("2026-10-01", 0), day("2026-10-02", 5), day("2026-10-03", 50)]) // Perşembe başlar
    expect(grid[0].slice(0, 3)).toEqual([null, null, null])
    expect(grid[0][3]?.level).toBe(0)
    const lv = levels([1, 2, 3, 4, 100])
    expect([lv(0), lv(1), lv(100)]).toEqual([0, 1, 4])
  })

  it("özet: en uzun seri, güncel seri, en yoğun gün", () => {
    const s = summary([day("a", 1), day("b", 2), day("c", 0), day("d", 9), day("e", 3)])
    expect(s).toEqual({ total: 15, longest: 2, current: 2, busiest: { day: "d", value: 9 } })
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
