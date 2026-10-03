import { describe, expect, it } from "vitest"

import { safeNext } from "./auth-urls"

describe("safeNext", () => {
  it("uygulama içi yolu korur", () => {
    expect(safeNext("/koleksiyonlar?x=1")).toBe("/koleksiyonlar?x=1")
  })

  it.each([undefined, "", "https://kotu.example", "//kotu.example", "/\\kotu.example", 42])(
    "dış adres ve geçersiz değer → / (%s)",
    (v) => expect(safeNext(v)).toBe("/")
  )
})
