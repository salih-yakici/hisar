import { describe, expect, it } from "vitest"

import { daysBetween, toLocalIsoDate } from "./dates"

describe("takvim günleri", () => {
  it("yerel gece yarısı sınırında aynı gün kalır (UTC'ye kaymaz)", () => {
    expect(toLocalIsoDate(new Date(2026, 10, 23, 0, 0, 1))).toBe("2026-11-23")
    expect(toLocalIsoDate(new Date(2026, 10, 23, 23, 59, 59))).toBe("2026-11-23")
  })

  it("aralıktaki bütün günler", () => {
    expect(daysBetween("2026-09-29", "2026-10-02")).toEqual(["2026-09-29", "2026-09-30", "2026-10-01", "2026-10-02"])
  })
})
