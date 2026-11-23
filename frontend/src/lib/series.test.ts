import { describe, expect, it } from "vitest"

import { bucketKey } from "./series"

describe("seri toplama", () => {
  it("günü haftanın pazartesisine ve ayın ilk gününe bağlar", () => {
    expect(bucketKey("2026-10-08", "week")).toBe("2026-10-05") // perşembe → pazartesi
    expect(bucketKey("2026-10-05", "week")).toBe("2026-10-05")
    expect(bucketKey("2026-10-11", "week")).toBe("2026-10-05") // pazar aynı hafta
    expect(bucketKey("2026-10-31", "month")).toBe("2026-10-01")
  })
})
