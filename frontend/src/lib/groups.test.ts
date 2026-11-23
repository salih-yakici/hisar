import { describe, expect, it } from "vitest"

import { canAddSubgroup } from "./groups"

describe("grup kısıtları (YT3 K11)", () => {
  it("alt grup yolu group_depth_max segmenti aşmaz", () => {
    expect(canAddSubgroup("departman", 2)).toBe(true)
    expect(canAddSubgroup("departman/finans", 2)).toBe(false)
    expect(canAddSubgroup("departman/finans/muhasebe", 4)).toBe(true)
  })
})
