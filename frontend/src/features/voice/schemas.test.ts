import { describe, expect, it } from "vitest"

import { lexiconSchema, toLexiconBody } from "./schemas"

const base = { term: "Maxi", reading: "", caseSensitive: false, note: "" }

describe("lexiconSchema", () => {
  it("telaffuzda okunuş zorunlu, tanınacak kelimede değil", () => {
    expect(lexiconSchema.safeParse({ ...base, kind: "tts" }).success).toBe(false)
    expect(lexiconSchema.safeParse({ ...base, kind: "tts", reading: "maksi" }).success).toBe(true)
    expect(lexiconSchema.safeParse({ ...base, kind: "stt" }).success).toBe(true)
  })

  it("gövde: tanınacak kelimede okunuş ve harf duyarlılığı gönderilmez", () => {
    expect(toLexiconBody({ ...base, kind: "stt", reading: "x", caseSensitive: true })).toEqual({
      kind: "stt",
      term: "Maxi",
      reading: null,
      case_sensitive: false,
      note: null,
    })
  })
})
