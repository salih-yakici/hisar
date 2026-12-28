import { beforeEach, describe, expect, it } from "vitest"

import { STORAGE_KEYS } from "@/lib/storage"
import { rememberSelection, restoreSelection } from "./last-selection"

const KEY = STORAGE_KEYS.playgroundLast
const A = "11111111-1111-4111-8111-111111111111"
const B = "22222222-2222-4222-8222-222222222222"
const C = "33333333-3333-4333-8333-333333333333"
const OWNER = "t1/ayse@example.com"

describe("playground son seçim", () => {
  beforeEach(() => sessionStorage.clear())

  it("seçim yoksa hiçbir şey dönmez", () => {
    expect(restoreSelection(KEY, {}, OWNER)).toBeNull()
  })

  it("adreste asistan yoksa son asistan ve konuşması döner", () => {
    rememberSelection(KEY, { assistant: A, conversation: C }, OWNER)
    expect(restoreSelection(KEY, {}, OWNER)).toEqual({ assistant: A, conversation: C })
  })

  it("adreste asistan varsa adres geçerli", () => {
    rememberSelection(KEY, { assistant: A, conversation: C }, OWNER)
    expect(restoreSelection(KEY, { assistant: B }, OWNER)).toBeNull()
  })

  it("asistan değişince eski konuşma taşınmaz", () => {
    rememberSelection(KEY, { assistant: A, conversation: C }, OWNER)
    rememberSelection(KEY, { assistant: B }, OWNER)
    expect(restoreSelection(KEY, {}, OWNER)).toEqual({ assistant: B, conversation: undefined })
  })

  it("başka kullanıcının son seçimi okunmaz; sahip yoksa hiçbir şey tutulmaz", () => {
    rememberSelection(KEY, { assistant: A, conversation: C }, OWNER)
    expect(restoreSelection(KEY, {}, "t1/mehmet@example.com")).toBeNull()
    rememberSelection(KEY, { assistant: B }, undefined)
    expect(restoreSelection(KEY, {}, undefined)).toBeNull()
  })
})
