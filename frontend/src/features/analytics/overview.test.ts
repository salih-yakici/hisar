/** Genel bakış yorumları: kanal sırası ve yorumu, ay gidişatı, "Bu dönem ne oldu?" kuralları (eşik altında susar). */
import { describe, expect, it } from "vitest"

import { channelRows, channelTakeaway, monthBurn, outcomes, overviewInsights } from "./overview"
import type { AssistantHealthReport, Usage, UsagePatterns } from "./types"

const t = (key: string, o: Record<string, unknown> = {}) => key.replace(/\{\{(\w+)\}\}/g, (_, n) => String(o[n]))
const metrics = (requests: number, spend = 0) =>
  ({ requests, failed: 0, prompt_tokens: 0, completion_tokens: 0, tokens: 0, spend }) as Usage["totals"]

function usage(now: number, before: number, extra: Partial<Usage> = {}): Usage {
  return {
    start: "2026-11-01",
    end: "2026-11-10",
    totals: metrics(now),
    previous: metrics(before),
    daily: [],
    by_model: [],
    by_key: [],
    by_assistant: [],
    monthly_budget: null,
    month_spend: 0,
    ...extra,
  }
}

const health = (rows: [string, number, number, number, number][]) =>
  ({
    assistants: rows.map(([slug, runs, answered, nf, errors]) => ({
      slug,
      name: slug.toUpperCase(),
      runs,
      answered,
      not_found: nf,
      errors,
      liked: 0,
      disliked: 0,
    })),
    daily: [],
  }) as unknown as AssistantHealthReport

describe("genel bakış yorumları", () => {
  it("kanallar sabit sırada, boş gün sıfır; büyüyen kanal söylenir", () => {
    const p = {
      channels: [
        { day: "2026-11-01", channel: "api", runs: 10 },
        { day: "2026-11-01", channel: "portal", runs: 50 },
        { day: "2026-11-03", channel: "api", runs: 30 },
        { day: "2026-11-03", channel: "portal", runs: 50 },
      ],
    } as UsagePatterns
    const { keys, rows } = channelRows(p, ["2026-11-01", "2026-11-02", "2026-11-03", "2026-11-04"])
    expect(keys).toEqual(["portal", "api"])
    expect(rows[1]).toEqual({ day: "2026-11-02", portal: 0, api: 0 })
    const take = channelTakeaway(keys, rows, (k) => k, t)
    expect(take).toContain("Ana kanal portal (kullanımın %71).")
    expect(take).toContain("api hızla büyüyor (+%200).")
    expect(channelTakeaway([], [], (k) => k, t)).toBeNull()
  })

  it("ay gidişatı: bugünkü hızla tahmin", () => {
    const m = usage(0, 0, {
      daily: [
        { day: "2026-11-01", metrics: metrics(0, 10), by_model: {}, by_key: {} },
        { day: "2026-11-02", metrics: metrics(0, 10), by_model: {}, by_key: {} },
      ],
      month_spend: 20,
      monthly_budget: 100,
    })
    const b = monthBurn(m, new Date(2026, 10, 2))
    expect(b.points).toEqual([
      { day: 1, spent: 10 },
      { day: 2, spent: 20 },
    ])
    expect(b.daysInMonth).toBe(30)
    expect(b.projected).toBe(300)
  })

  it("bulgular: kullanım değişimi ve en büyük asistan, cevapsız konu, bütçe; küçük değişim söylenmez", () => {
    const h = health([
      ["ik", 80, 60, 15, 5],
      ["satis", 20, 18, 2, 0],
    ])
    const p = {
      topics: [
        { assistant_slug: "ik", assistant_name: "İK", label: "Masraf?", questions: 30, people: 9, not_found: 10 },
      ],
    } as UsagePatterns
    const out = overviewInsights(usage(120, 100, { monthly_budget: 1000, month_spend: 0 }), h, p, t)
    expect(out.map((i) => i.id)).toEqual(["usage", "not_found", "budget"])
    expect(out[0]).toMatchObject({ tone: "up", title: "Kullanım %20 arttı", ref: "ik" })
    expect(out[1].title).toBe("Cevapsız sorular tek konuda yoğun (%59)")
    expect(overviewInsights(usage(105, 100), h, undefined, t).map((i) => i.id)).toEqual(["not_found", "errors"])
    expect(outcomes(h.assistants)).toEqual({ runs: 100, answered: 78, notFound: 17, errors: 5 })
  })
})

describe("asistan bulguları", () => {
  const base = {
    runs: 100,
    notFound: 4,
    errors: 1,
    p95ms: 3000,
    up: 10,
    down: 0,
    reasons: {},
    errorsByCategory: {},
    topics: [],
  }
  it("eşik altında susar", async () => {
    const { assistantInsights } = await import("./overview")
    expect(assistantInsights(base, t)).toEqual([])
  })
  it("cevapsız konu, düşük memnuniyet ve neden, baskın hata türü; hata yoksa yavaşlık", async () => {
    const { assistantInsights } = await import("./overview")
    const out = assistantInsights(
      {
        ...base,
        notFound: 10,
        errors: 8,
        up: 6,
        down: 6,
        reasons: { yanlış: 4, eksik: 2 },
        errorsByCategory: { timeout: 6, model: 2 },
        topics: [{ label: "Masraf?", questions: 20, not_found: 5 }],
      },
      t
    )
    expect(out.map((i) => i.title)).toEqual([
      "Cevapsız sorular tek konuda yoğun (%50)",
      "Memnuniyet %50",
      "Hata oranı %8",
    ])
    expect(out[1].text).toContain("“yanlış” (4)")
    expect(out[2].text).toBe("Hataların %75 kadarı “timeout” türünde.")
    expect(assistantInsights({ ...base, p95ms: 20_000 }, t).map((i) => i.title)).toEqual(["En yavaş yanıtlar 20 sn"])
  })
})

describe("yayın işaretleri", () => {
  it("aynı güne düşenler tek numarada, gün sırasıyla", async () => {
    const { eventMarks } = await import("@/features/analytics/components/overview/charts-parts")
    expect(
      eventMarks([
        { day: "2026-11-03", kind: "publish", label: "B v2", ref: "b" },
        { day: "2026-11-02", kind: "publish", label: "A v1", ref: "a" },
        { day: "2026-11-03", kind: "publish", label: "C v5", ref: "c" },
      ])
    ).toEqual([
      { n: 1, day: "2026-11-02", labels: ["A v1"] },
      { n: 2, day: "2026-11-03", labels: ["B v2", "C v5"] },
    ])
  })
})
