import { describe, expect, it } from "vitest"

import { enumMap } from "./enum-map"

/** Üretilen `<ad>Values` dizisinin biçimi: salt okunur, öğe tipi birleşim. */
type Mode = "a" | "b" | "c"
const modeValues: ReadonlyArray<Mode> = ["a", "b", "c"]

describe("enumMap", () => {
  it("tam harita: her değerin satırı, değer tipi korunur", () => {
    const map = enumMap(modeValues)<number>({ a: 1, b: 2, c: 3 })
    expect(map).toEqual({ a: 1, b: 2, c: 3 })
  })

  it("eksik satır derleme hatasıdır", () => {
    // @ts-expect-error `c` satırı yok (tsc -b test dosyalarını derler; hata kaybolursa bu satır kırılır)
    const map = enumMap(modeValues)<number>({ a: 1, b: 2 })
    expect(map).toEqual({ a: 1, b: 2 })
  })

  it("bekleyen (kümede olmayan) satır derlenir ama dönen haritaya girmez", () => {
    const map = enumMap(modeValues)<number>({ a: 1, b: 2, c: 3, d: 4 })
    expect(Object.keys(map)).toEqual(["a", "b", "c"])
    expect("d" in map).toBe(false)
  })

  it("alt küme: dışlanan değerin satırı gerekmez", () => {
    const map = enumMap(modeValues)<string, Exclude<Mode, "c">>({ a: "A", b: "B" })
    expect(map).toEqual({ a: "A", b: "B" })
  })

  it("sıra satırların yazıldığı sıradır", () => {
    const map = enumMap(modeValues)<number>({ c: 3, a: 1, b: 2 })
    expect(Object.keys(map)).toEqual(["c", "a", "b"])
  })
})
