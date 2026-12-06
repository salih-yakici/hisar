import { afterEach, describe, expect, it, vi } from "vitest"

import { formatCalendarDate, formatDate, formatNumber, formatSpend } from "@/lib/format"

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

describe("takvim günü (saatsiz tarih)", () => {
  afterEach(() => vi.unstubAllEnvs())

  it("UTC'nin batısında bir gün önceye kaymaz", () => {
    vi.stubEnv("TZ", "America/New_York")
    expect(formatCalendarDate("2026-12-01")).toBe("1 Ara 2026")
    expect(formatCalendarDate(null)).toBe("—")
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

describe("yüzde ve süre (DZ5 adım 4)", () => {
  it("tr: yüzde tek kural (%10 altı 1 ondalık), pay / bütün, saniye ve saat", async () => {
    const { formatPercent, formatSeconds, formatClock } = await import("./format")
    expect(formatPercent(0.123)).toBe("%12")
    expect(formatPercent(0.034)).toBe("%3,4")
    expect(formatPercent(3, 4)).toBe("%75")
    expect(formatPercent(1, 0)).toBe("—")
    expect(formatSeconds(1500)).toBe("1,5")
    expect(formatClock(65)).toBe("1:05")
    expect(formatClock(3725)).toBe("1:02:05")
  })

  it("en: aynı değerler İngilizce biçimde", async () => {
    const { setLanguage } = await import("./i18n")
    const { formatPercent, formatSeconds } = await import("./format")
    await setLanguage("en")
    try {
      expect(formatPercent(0.123)).toBe("12%")
      expect(formatPercent(3, 4)).toBe("75%")
      expect(formatSeconds(1500)).toBe("1.5")
    } finally {
      await setLanguage("tr")
    }
  })
})
