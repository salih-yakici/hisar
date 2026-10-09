import { describe, expect, it } from "vitest"

import { bucket, bucketKey, daysBetween } from "./series"

describe("seri toplama", () => {
  it("günü haftanın pazartesisine ve ayın ilk gününe bağlar", () => {
    expect(bucketKey("2026-10-08", "week")).toBe("2026-10-05") // perşembe → pazartesi
    expect(bucketKey("2026-10-05", "week")).toBe("2026-10-05")
    expect(bucketKey("2026-10-11", "week")).toBe("2026-10-05") // pazar aynı hafta
    expect(bucketKey("2026-10-31", "month")).toBe("2026-10-01")
  })

  it("sayısal alanları toplar, gün serisini aynen bırakır", () => {
    const rows = [
      { day: "2026-10-05", up: 1, down: 0 },
      { day: "2026-10-07", up: 2, down: 1 },
      { day: "2026-10-12", up: 0, down: 3 },
    ]
    expect(bucket(rows, "day")).toBe(rows)
    expect(bucket(rows, "week")).toEqual([
      { day: "2026-10-05", up: 3, down: 1 },
      { day: "2026-10-12", up: 0, down: 3 },
    ])
    expect(bucket(rows, "month")).toEqual([{ day: "2026-10-01", up: 3, down: 4 }])
  })

  it("aralıktaki bütün günler", () => {
    expect(daysBetween("2026-09-29", "2026-10-02")).toEqual(["2026-09-29", "2026-09-30", "2026-10-01", "2026-10-02"])
  })
})
