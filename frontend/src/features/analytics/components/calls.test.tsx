/** Sesli görüşme bileşenleri: ayrıntıda konuşmacılar, kesilen cümle, kontrol listesi sonucu ve kanıt; metin silinmişse
 * açıklama; analiz sürerken durum. Özet kartları ve boş dağılım metinleri. */
import { render, screen } from "@testing-library/react"
import { describe, expect, it } from "vitest"

import type { VoiceCallDetail, VoiceCallStats } from "../types"
import { CallDetail } from "./call-detail"
import { CallsSummary } from "./calls-summary"

const DETAIL: VoiceCallDetail = {
  id: "c1",
  assistant: "destek",
  actor: "ali@test",
  created_at: "2026-11-10T09:00:00Z",
  duration_s: 60,
  turns: 1,
  end_reason: "silence",
  errors: ["stt:speech_unavailable"],
  interruptions: 1,
  latency_avg_ms: 1200,
  analysis_status: "done",
  sentiment: "olumlu",
  quality_score: 0.5,
  stt: { avg_ms: 200, max_ms: 300 },
  llm: { avg_ms: 800, max_ms: null },
  tts: { avg_ms: null, max_ms: null },
  user_talk_s: 12,
  bot_talk_s: 30,
  latency_p95_ms: 1900,
  summary: "Ali izin sordu.",
  topics: ["izin"],
  reason: "İzin hakkı",
  checklist: [
    { item: "Ad soruldu mu?", result: "uydu", evidence: "Adınız?", turn: 0 },
    { item: "Yasak ifade?", result: "uymadi", evidence: "", turn: null },
  ],
  analysis_error: null,
  purged: false,
  transcript: [
    { seq: 0, role: "assistant", text: "Adınız?", at_ms: 0, interrupted: false },
    { seq: 1, role: "user", text: "Ali", at_ms: 7400, interrupted: false },
    { seq: 2, role: "assistant", text: "On dört", at_ms: 9000, interrupted: true },
  ],
}

describe("sesli görüşme ayrıntısı", () => {
  it("konuşmacılar, an, kesilen cümle, kontrol listesi", () => {
    render(<CallDetail call={DETAIL} assistantName="Destek" />)
    expect(screen.getAllByText(/Sanal temsilci/)).toHaveLength(2)
    expect(screen.getByText(/0:07/)).toBeInTheDocument()
    expect(screen.getByText(/sözü kesildi/)).toBeInTheDocument()
    expect(screen.getByText("Uydu")).toBeInTheDocument()
    expect(screen.getByText("Uymadı")).toBeInTheDocument()
    expect(screen.getByRole("button", { name: "transkriptte gör" })).toBeInTheDocument()
    expect(screen.getByText(/speech_unavailable/)).toBeInTheDocument()
  })

  it("metin silinmişse açıklar; analiz sürerken durum", () => {
    render(
      <CallDetail call={{ ...DETAIL, purged: true, transcript: [], analysis_status: "pending" }} assistantName="D" />
    )
    expect(screen.getByText(/Saklama süresi dolduğu için/)).toBeInTheDocument()
    expect(screen.getByText("Analiz sürüyor")).toBeInTheDocument()
    expect(screen.queryByRole("button", { name: "transkriptte gör" })).toBeNull()
  })
})

describe("sesli görüşme özeti", () => {
  it("kartlar ve boş dağılımlar", () => {
    const stats: VoiceCallStats = {
      start: "2026-11-01",
      end: "2026-11-02",
      calls: 4,
      avg_duration_s: 65,
      avg_turns: 3.2,
      error_rate: 0.25,
      errors_by_stage: { stt: 1 },
      avg_stt_ms: 200,
      avg_llm_ms: 800,
      avg_tts_ms: 400,
      avg_latency_ms: 1300,
      avg_interruptions: 0.5,
      talk_user_pct: null,
      talk_bot_pct: null,
      silence_pct: null,
      avg_quality: null,
      analyzed: 0,
      end_reasons: { silence: 4 },
      sentiments: {},
      topics: [],
      checks: [],
      daily: [
        { day: "2026-11-01", calls: 3, errored: 1, left: 0 },
        { day: "2026-11-02", calls: 1, errored: 0, left: 1 },
      ],
      funnel: { started: 4, user_spoke: 4, answered: 4, clean: 3, positive: 0 },
      latency_pct: { total: { p50_ms: 1300, p95_ms: 2100 } },
      weekly: [],
      retention_days: 30,
    }
    render(<CallsSummary stats={stats} />)
    expect(screen.getByText("1 dk 05 sn")).toBeInTheDocument()
    expect(screen.getByText(/Yazıya dökme 1/)).toBeInTheDocument()
    expect(screen.getAllByText("Analiz edilen görüşme yok.")).toHaveLength(2)
    expect(screen.getByText(/kalite kontrol listesi eklenince/)).toBeInTheDocument()
  })
})
