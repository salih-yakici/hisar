import { describe, expect, it } from "vitest"

import { matches } from "./grid-toolbar"

describe("ızgara araması", () => {
  it("Türkçe büyük/küçük harf duyarsız", () => {
    expect(matches("insan", "İnsan Kaynakları")).toBe(true)
    expect(matches("IŞIK", "ışık sözleşmesi")).toBe(true)
    expect(matches("", "x")).toBe(true)
    expect(matches("yok", "İnsan", null)).toBe(false)
  })
})
