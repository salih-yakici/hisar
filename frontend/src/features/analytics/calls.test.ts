/** Sesli görüşme biçimleri: süre, an, yüzde, hata aşaması. */
import { describe, expect, it } from "vitest"

import { clock, formatSeconds, percent, stageOf } from "./calls"

/** Eski hafta alanları V4'e dek tipte zorunlu; okunmaz. Yayılımla verilir: V4 alanları kaldırınca derleme kırılmaz. */
const LEGACY_WEEK = { olumlu: 0, notr: 0, olumsuz: 0 }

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

describe("sesli görüşme bulguları", () => {
  const t = (key: string, o: Record<string, unknown> = {}) => key.replace(/\{\{(\w+)\}\}/g, (_, n) => String(o[n]))
  const base = {
    calls: 100,
    error_rate: 0.01,
    errors_by_stage: {},
    avg_latency_ms: 1200,
    checks: [],
    weekly: [],
    latency_pct: { total: { p50_ms: 1300, p95_ms: 2300 } },
  } as unknown as import("./types").VoiceCallStats
  it("en zayıf madde, hata aşaması, gecikme, ton seyri", async () => {
    const { voiceInsights } = await import("./calls")
    const out = voiceInsights(
      {
        ...base,
        error_rate: 0.06,
        errors_by_stage: { stt: 7, tts: 3 },
        latency_pct: { total: { p50_ms: 2800, p95_ms: 3600 } },
        checks: [
          { item: "Ad?", met: 62, failed: 38, not_applicable: 0 },
          { item: "Yasak?", met: 95, failed: 5, not_applicable: 3 },
        ],
        weekly: [
          { week: "2026-10-12", positive: 6, neutral: 2, negative: 2, ...LEGACY_WEEK },
          { week: "2026-11-02", positive: 9, neutral: 1, negative: 0, ...LEGACY_WEEK },
        ],
      },
      t
    )
    expect(out.map((i) => i.id)).toEqual(["check", "errors", "latency", "mood"])
    expect(out[0]).toMatchObject({ title: "“Ad?” uyumu %62", check: "Ad?" })
    expect(out[1].text).toBe("Hataların çoğu yazıya dökme aşamasında (%70).")
    expect(out[2]).toMatchObject({ tone: "warn", title: "Yanıt hızı hedefin üstünde" })
    expect(out[3]).toMatchObject({ tone: "up", text: "Olumsuz görüşmeler %20 → %0." })
    expect(voiceInsights(base, t).map((i) => i.id)).toEqual(["latency"])
  })
})
