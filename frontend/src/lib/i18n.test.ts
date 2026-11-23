import { afterEach, describe, expect, it } from "vitest"

import { ApiError } from "@/lib/api-error"
import { errorMessage } from "@/lib/errors"
import { formatBytes, formatNumber } from "@/lib/format"
import i18next from "i18next"

import { currentLanguage, setLanguage } from "@/lib/i18n"
import { STORAGE_KEYS } from "@/lib/storage"

describe("dil seçimi (ADR-023)", () => {
  afterEach(async () => {
    await setLanguage("tr")
    localStorage.clear()
  })

  it("varsayılan Türkçe; anahtar metnin kendisi", () => {
    expect(currentLanguage()).toBe("tr")
    expect(i18next.t("Koleksiyon oluştur")).toBe("Koleksiyon oluştur")
    expect(document.documentElement.lang).toBe("tr")
  })

  it("İngilizcede çeviri, çoğul, biçim ve hata iletisi; seçim hatırlanır", async () => {
    await setLanguage("en")
    expect(localStorage.getItem(STORAGE_KEYS.language)).toBe("en")
    expect(document.documentElement.lang).toBe("en")
    expect(i18next.t("Koleksiyon oluştur")).toBe("Create collection")
    expect(i18next.t("{{count}} koleksiyon", { count: 1 })).toBe("1 collection")
    expect(i18next.t("{{count}} koleksiyon", { count: 3 })).toBe("3 collections")
    expect(formatNumber(200000)).toBe("200,000")
    expect(formatBytes(1536)).toBe("1.5 KB")
    expect(formatBytes(512)).toBe("512 bytes")
    expect(errorMessage(new ApiError(403, "forbidden", null))).toMatch(/^You don't have permission/)
  })
})
