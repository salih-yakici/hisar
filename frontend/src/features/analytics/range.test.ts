import { describe, expect, it } from "vitest"

import { DEFAULT_RANGE, rangeSearch } from "./range"

describe("adresteki dönem", () => {
  it("geçerli değer kalır, geçersiz değer varsayılana düşer", () => {
    expect(rangeSearch.parse("7d")).toBe("7d")
    expect(rangeSearch.parse("ozet") ?? DEFAULT_RANGE).toBe("30d")
    expect(rangeSearch.parse(undefined) ?? DEFAULT_RANGE).toBe("30d")
  })
})
