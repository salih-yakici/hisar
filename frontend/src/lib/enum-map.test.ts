import { describe, expect, it } from "vitest"
import { z } from "zod"

import { enumMap, nonNullValues } from "./enum-map"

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

/** Satır içi `(…) | null` alanının `*AnyOf0Values` dizisinin biçimi (null yalnızca tipte). */
type Result = "uydu" | "uymadi"
const resultValues: ReadonlyArray<Result | null> = ["uydu", "uymadi"]

describe("null kuralı (K9)", () => {
  it("(a) null'lı diziyle enumMap: yalnızca null olmayan değerlerin satırı yeterli", () => {
    const map = enumMap(resultValues)<string>({ uydu: "U", uymadi: "M" })
    expect(map).toEqual({ uydu: "U", uymadi: "M" })
  })

  it("(b) boş alan denetlenmeden haritaya bakmak derleme hatası (TS2538)", () => {
    const map = enumMap(resultValues)<string>({ uydu: "U", uymadi: "M" })
    // @ts-expect-error null / undefined indeks olamaz: boş durum kullanım yerinde denetlenmeli
    const look = (field: Result | null | undefined) => map[field]
    expect(look(null)).toBeUndefined()
    // Bilgi: `map[field!]` derlenir; bu yazım kuralla değil incelemeyle yakalanır (K10), lint planıyla eslint yakalar
  })

  it("(c) denetimle derlenir ve doğru değeri verir", () => {
    const map = enumMap(resultValues)<string>({ uydu: "U", uymadi: "M" })
    const label = (field: Result | null | undefined) => (field ? map[field] : "boş")
    expect(label("uymadi")).toBe("M")
    expect(label(null)).toBe("boş")
  })

  it("(d) eksik satır hâlâ hata", () => {
    // @ts-expect-error `uymadi` satırı yok
    const map = enumMap(resultValues)<string>({ uydu: "U" })
    expect(map).toEqual({ uydu: "U" })
  })

  it("(e) sentetik null'lı dizi: nonNullValues null'ı atar ve sırayı korur; z.enum null'ı reddeder", () => {
    const values: ReadonlyArray<"a" | "b" | null> = ["a", null, "b"]
    expect(nonNullValues(values)).toEqual(["a", "b"])
    const schema = z.enum(nonNullValues(values))
    expect(schema.safeParse(null).success).toBe(false)
    expect(schema.safeParse("b").success).toBe(true)
    // @ts-expect-error çıktı tipinde null yok
    const out: z.output<typeof schema> = null
    expect(out).toBeNull()
  })
})
