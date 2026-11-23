import { describe, expect, it } from "vitest"

import { isLive, isUnfinished } from "./status"

describe("görev koşusu durumu", () => {
  it.each([
    ["queued", true, true],
    ["running", true, true],
    ["requires_action", false, true],
    ["completed", false, false],
    ["failed", false, false],
    ["cancelled", false, false],
  ] as const)("%s: sürüyor %s, bitmedi %s", (status, live, unfinished) => {
    expect(isLive(status)).toBe(live)
    expect(isUnfinished(status)).toBe(unfinished)
  })
})
