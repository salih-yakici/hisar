import { describe, expect, it } from "vitest"

import { daysLeft } from "./trash-panel"

describe("Silinenler (YT3 K12 c)", () => {
  it("kalıcı silinmeye kalan gün, en az sıfır", () => {
    const now = Date.parse("2026-11-21T12:00:00Z")
    expect(daysLeft("2026-11-20T12:00:00Z", 30, now)).toBe(29)
    expect(daysLeft("2026-10-01T00:00:00Z", 30, now)).toBe(0)
  })
})
