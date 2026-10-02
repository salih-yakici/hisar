import { describe, expect, it } from "vitest"

import { formatDate, formatNumber, formatSpend } from "@/lib/format"

describe("tr-TR biçim", () => {
  it("sayı binlik ayracı nokta", () => expect(formatNumber(200000)).toBe("200.000"))
  it("boş değer tire", () => expect(formatDate(null)).toBe("—"))
  it("harcama ondalık virgül", () => expect(formatSpend(1.5)).toContain("1,50"))
})
