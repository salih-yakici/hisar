import { describe, expect, it } from "vitest"

import { formatDate, formatNumber, formatSpend } from "@/lib/format"

describe("tr-TR biçim", () => {
  it("sayı binlik ayracı nokta", () => expect(formatNumber(200000)).toBe("200.000"))
  it("boş değer tire", () => expect(formatDate(null)).toBe("—"))
  it("harcama ondalık virgül", () => expect(formatSpend(1.5)).toContain("1,50"))
  it("harcama platform para biriminde; küçük tutar 4 ondalık", () => {
    expect(formatSpend(12, "TRY")).toContain("₺")
    expect(formatSpend(0.0008, "TRY")).toContain("0,0008")
    expect(formatSpend(3, "USD")).toContain("$")
  })
})

describe("formatBytes", () => {
  it("1024 tabanı, tr-TR ondalık, bölünmez boşluk", async () => {
    const { formatBytes } = await import("./format")
    expect(formatBytes(512)).toBe("512 bayt")
    expect(formatBytes(1536)).toBe("1,5 KB")
    expect(formatBytes(52428800)).toBe("50 MB")
    expect(formatBytes(null)).toBe("—")
  })
})
