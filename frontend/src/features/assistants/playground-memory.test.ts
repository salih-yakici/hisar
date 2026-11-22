import { beforeEach, describe, expect, it } from "vitest"

import { rememberPlayground, restorePlayground } from "./playground-memory"

const A = "11111111-1111-4111-8111-111111111111"
const B = "22222222-2222-4222-8222-222222222222"
const C = "33333333-3333-4333-8333-333333333333"
const OWNER = "t1/ayse@example.com"

describe("playground son seçim", () => {
  beforeEach(() => sessionStorage.clear())

  it("seçim yoksa hiçbir şey dönmez", () => {
    expect(restorePlayground({}, OWNER)).toBeNull()
  })

  it("adreste asistan yoksa son asistan ve konuşması döner", () => {
    rememberPlayground({ assistant: A, conversation: C }, OWNER)
    expect(restorePlayground({}, OWNER)).toEqual({ assistant: A, conversation: C })
  })

  it("adreste asistan varsa adres geçerli", () => {
    rememberPlayground({ assistant: A, conversation: C }, OWNER)
    expect(restorePlayground({ assistant: B }, OWNER)).toBeNull()
  })

  it("asistan değişince eski konuşma taşınmaz", () => {
    rememberPlayground({ assistant: A, conversation: C }, OWNER)
    rememberPlayground({ assistant: B }, OWNER)
    expect(restorePlayground({}, OWNER)).toEqual({ assistant: B, conversation: undefined })
  })

  it("başka kullanıcının son seçimi okunmaz; sahip yoksa hiçbir şey tutulmaz", () => {
    rememberPlayground({ assistant: A, conversation: C }, OWNER)
    expect(restorePlayground({}, "t1/mehmet@example.com")).toBeNull()
    rememberPlayground({ assistant: B }, undefined)
    expect(restorePlayground({}, undefined)).toBeNull()
  })
})
