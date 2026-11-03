import { afterEach, describe, expect, it, vi } from "vitest"
import { lastDays } from "./today-strip"

describe("son 7 gün", () => {
  afterEach(() => vi.useRealTimers())
  it("güne göre toplar, eksik gün 0, bugün en sonda", () => {
    vi.useFakeTimers()
    vi.setSystemTime(new Date("2026-11-03T10:00:00Z"))
    const rows = [
      { day: "2026-11-03", runs: 5 },
      { day: "2026-11-03", runs: 2 },
      { day: "2026-10-30", runs: 4 },
      { day: "2026-10-20", runs: 99 },
    ]
    expect(lastDays(rows, (r) => r.runs)).toEqual([0, 0, 4, 0, 0, 0, 7])
  })
})
