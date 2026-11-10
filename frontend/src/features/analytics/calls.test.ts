/** Sesli görüşme biçimleri: süre, an, yüzde, hata aşaması. */
import { describe, expect, it } from "vitest"

import { clock, formatSeconds, percent, stageOf } from "./calls"

describe("sesli görüşme biçimleri", () => {
  it("süre ve an", () => {
    const t = (key: string, o: Record<string, unknown> = {}) => key.replace(/\{\{(\w+)\}\}/g, (_, n) => String(o[n]))
    expect(formatSeconds(null, t)).toBe("—")
    expect(formatSeconds(42.4, t)).toBe("42 sn")
    expect(formatSeconds(185, t)).toBe("3 dk 05 sn")
    expect(clock(7_400)).toBe("0:07")
    expect(clock(750_000)).toBe("12:30")
  })

  it("yüzde ve aşama", () => {
    expect(percent(null)).toBe("—")
    expect(percent(0.24).replace(/\s/g, "")).toBe("%24")
    expect(stageOf("stt:speech_unavailable")).toBe("stt")
    expect(stageOf("budget_exceeded")).toBe("other")
    expect(stageOf("xyz:a")).toBe("other")
  })
})
