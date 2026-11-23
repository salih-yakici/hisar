import { afterEach, describe, expect, it, vi } from "vitest"

import { readLocal, STORAGE_KEYS, writeLocal } from "./storage"

describe("depolama anahtarları ve yardımcıları", () => {
  afterEach(() => vi.restoreAllMocks())

  it("anahtarlar hisar.<alan>.<ad> biçiminde, İngilizce ve tekil", () => {
    const values = Object.values(STORAGE_KEYS)
    expect(values.filter((v) => !/^hisar\.[a-z0-9.-]+$/.test(v))).toEqual([])
    expect(new Set(values).size).toBe(values.length)
  })

  it("depo erişimi hata fırlatınca okuma null döner, yazma sessizce geçer", () => {
    vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => {
      throw new Error("SecurityError")
    })
    vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
      throw new Error("QuotaExceededError")
    })
    expect(readLocal(STORAGE_KEYS.theme)).toBeNull()
    expect(() => writeLocal(STORAGE_KEYS.theme, "dark")).not.toThrow()
  })
})
