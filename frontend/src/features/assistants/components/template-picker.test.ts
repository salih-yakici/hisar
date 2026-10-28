import { describe, expect, it } from "vitest"

import { isNewTemplate } from "./template-picker"

describe("katalogda Yeni rozeti (SK)", () => {
  const now = Date.parse("2026-10-28T12:00:00Z")
  it("operatör şablonu ilk 14 gün yeni; yerleşik şablon hiç", () => {
    expect(isNewTemplate({ published_at: "2026-10-20T00:00:00Z" }, now)).toBe(true)
    expect(isNewTemplate({ published_at: "2026-10-10T00:00:00Z" }, now)).toBe(false)
    expect(isNewTemplate({ published_at: null }, now)).toBe(false)
  })
})
