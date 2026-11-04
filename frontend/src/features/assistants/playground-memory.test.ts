import { beforeEach, describe, expect, it } from "vitest"

import { rememberPlayground, restorePlayground } from "./playground-memory"

const A = "11111111-1111-4111-8111-111111111111"
const B = "22222222-2222-4222-8222-222222222222"
const C = "33333333-3333-4333-8333-333333333333"

describe("playground son seçim", () => {
  beforeEach(() => sessionStorage.clear())

  it("seçim yoksa hiçbir şey dönmez", () => {
    expect(restorePlayground({})).toBeNull()
  })

  it("adreste asistan yoksa son asistan ve konuşması döner", () => {
    rememberPlayground({ assistant: A, conversation: C })
    expect(restorePlayground({})).toEqual({ assistant: A, conversation: C })
  })

  it("adreste asistan varsa adres geçerli", () => {
    rememberPlayground({ assistant: A, conversation: C })
    expect(restorePlayground({ assistant: B })).toBeNull()
  })

  it("asistan değişince eski konuşma taşınmaz", () => {
    rememberPlayground({ assistant: A, conversation: C })
    rememberPlayground({ assistant: B })
    expect(restorePlayground({})).toEqual({ assistant: B, conversation: undefined })
  })
})
