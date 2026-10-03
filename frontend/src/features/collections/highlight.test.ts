import { describe, expect, it } from "vitest"

import { highlight, queryPrefixes } from "./highlight"

describe("arama vurgusu", () => {
  it("ilk 5 harf önekini alır, kısa kelimeleri atar", () => {
    expect(queryPrefixes("Yıllık izin kaç gün? o ve")).toEqual(["yıllı", "izin", "kaç", "gün"])
  })

  it("çekimli biçimi ve Türkçe büyük harfi işaretler", () => {
    const parts = highlight("İzinler: yıllık izni değil, İZİN hakkı.", queryPrefixes("izin"))
    expect(parts.filter((p) => p.match).map((p) => p.text)).toEqual(["İzinler", "İZİN"])
    expect(parts.map((p) => p.text).join("")).toBe("İzinler: yıllık izni değil, İZİN hakkı.")
  })

  it("önek yoksa metin olduğu gibi", () => {
    expect(highlight("metin", [])).toEqual([{ text: "metin", match: false }])
  })
})
