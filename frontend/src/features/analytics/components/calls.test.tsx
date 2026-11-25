/** Sesli görüşme bileşenleri: ayrıntıda konuşmacılar, kesilen cümle, kontrol listesi sonucu ve kanıt; metin silinmişse
 * açıklama; analiz sürerken durum. Özet kartları ve boş dağılım metinleri. */
import { render, screen } from "@testing-library/react"
import { describe, expect, it } from "vitest"

import type { VoiceCallDetail } from "../types"
import { CallDetail } from "./call-detail"
import { DailyOutcome, FunnelBars, LatencyBudget, WeeklyMood } from "@/features/analytics/components/voice-chart-parts"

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
  sentiment: "positive",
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
    { item: "Ad soruldu mu?", result: "met", evidence: "Adınız?", turn: 0 },
    { item: "Yasak ifade?", result: "not_met", evidence: "", turn: null },
  ],
  analysis_error: null,
  purged: false,
  transcript: [
    { seq: 0, role: "assistant", text: "Adınız?", at_ms: 0, interrupted: false },
    { seq: 1, role: "user", text: "Ali", at_ms: 7400, interrupted: false },
    { seq: 2, role: "assistant", text: "On dört", at_ms: 9000, interrupted: true },
  ],
}

/** Eski hafta alanları V4'e dek tipte zorunlu; okunmaz. Yayılımla verilir: V4 alanları kaldırınca derleme kırılmaz. */
const LEGACY_WEEK = { olumlu: 0, notr: 0, olumsuz: 0 }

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

describe("sesli görüşme grafikleri", () => {
  it("huni en büyük düşüşü işaretler; gecikme hedefi aşınca kırmızı; haftalık ton ve günlük sonuç çizilir", () => {
    const { container } = render(
      <>
        <FunnelBars funnel={{ started: 100, user_spoke: 95, answered: 92, clean: 86, positive: 60 }} />
        <LatencyBudget
          pct={{
            stt: { p50_ms: 300, p95_ms: 500 },
            llm: { p50_ms: 600, p95_ms: 1200 },
            tts: { p50_ms: 400, p95_ms: 600 },
            total: { p50_ms: 1300, p95_ms: 2700 },
          }}
        />
        <WeeklyMood weekly={[{ week: "2026-11-02", positive: 6, neutral: 2, negative: 2, ...LEGACY_WEEK }]} />
        <DailyOutcome daily={[{ day: "2026-11-01", calls: 3, errored: 1, left: 1 }]} />
      </>
    )
    expect(screen.getByText(/26 görüşmede ton olumlu değildi/).className).toContain("text-warning")
    expect(screen.getByText(/5 görüşmede kullanıcı hiç konuşmadı/)).toBeInTheDocument()
    expect(screen.getByText("2,7 sn").className).toContain("text-destructive")
    expect(screen.getByText("1,3 sn").className).not.toContain("text-destructive")
    expect(screen.getByText("%20")).toBeInTheDocument()
    expect(container.querySelector("[role=img]")).not.toBeNull()
  })
})
