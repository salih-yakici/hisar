/** Hız ölçüleri (GA): ana ekran aşama tablosu (ortalama, p50, p95, görüşme başına toplam; p50 / p95 açıklaması klavyeyle
 * erişilir), görüşme detayında servis süreleri (ortalama, en uzun, toplam), "İlk ses" ile "Seslendirmenin tamamı" ayrı,
 * bekleme aşama toplamı değil; kırılım çubuğu ve tablosu; toplamı olmayan eski görüşmede açıklama. */
import { render, screen, within } from "@testing-library/react"
import { describe, expect, it } from "vitest"

import type { VoiceCallDetail, VoiceCallStats } from "../types"
import { CallMetrics, StageTable } from "./call-metrics"

const CALL = {
  duration_s: 60,
  turns: 4,
  interruptions: 1,
  latency_avg_ms: 1800,
  latency_p95_ms: 2600,
  user_talk_s: 20,
  bot_talk_s: 30,
  stt: { avg_ms: 300, max_ms: 400, total_ms: 1200 },
  llm: { avg_ms: 900, max_ms: 1100, total_ms: 3600 },
  tts: { avg_ms: 600, max_ms: 700, total_ms: 2400 },
} as unknown as VoiceCallDetail

const STATS = {
  avg_stt_ms: 300,
  avg_llm_ms: 900,
  avg_tts_ms: 600,
  avg_latency_ms: 1800,
  latency_pct: {
    stt: { p50_ms: 280, p95_ms: 420 },
    llm: { p50_ms: 850, p95_ms: 1300 },
    tts: { p50_ms: 550, p95_ms: 800 },
    total: { p50_ms: 1700, p95_ms: 2500 },
  },
  avg_totals: { stt: 1200, llm: 3600, tts: 2400 },
} as unknown as VoiceCallStats

describe("hız ölçüleri", () => {
  it("ana ekran: aşama satırları, toplam bekleme ve p50 / p95 açıklama düğmeleri", () => {
    render(<StageTable stats={STATS} />)
    const llm = screen.getByRole("row", { name: /Cevabın ilk parçası/ })
    expect(within(llm).getByText("0,9 sn")).toBeInTheDocument()
    expect(within(llm).getByText("3,6 sn")).toBeInTheDocument()
    const total = screen.getByRole("row", { name: /Toplam bekleme/ })
    expect(within(total).getAllByRole("cell").at(-1)).toHaveTextContent("—")
    expect(screen.queryByText("7,2 sn")).not.toBeInTheDocument()
    const tts = screen.getByRole("row", { name: /^İlk ses/ })
    expect(within(tts).getAllByRole("cell").at(-1)).toHaveTextContent("—")
    const full = screen.getByRole("row", { name: /Seslendirmenin tamamı/ })
    expect(within(full).getByText("2,4 sn")).toBeInTheDocument()
    expect(screen.getByRole("button", { name: "p50 nedir?" })).toBeInTheDocument()
    expect(screen.getByRole("button", { name: "p95 nedir?" })).toBeInTheDocument()
  })

  it("görüşme detayı: servis süreleri üç sütun, ilk ses ile seslendirmenin tamamı ayrı, bekleme satırı; konuşma payı", () => {
    const parts = { transcription: 300, llm_inference: 900, speech_synthesis: 600 }
    render(<CallMetrics call={{ ...CALL, latency_parts: parts } as VoiceCallDetail} />)
    for (const name of ["Ortalama", "En uzun", "Bu görüşmede toplam"])
      expect(screen.getByRole("columnheader", { name })).toBeInTheDocument()
    const stt = screen.getByRole("row", { name: /^Sesi yazıya dökme STT/ })
    expect(within(stt).getByText("300 ms")).toBeInTheDocument()
    expect(within(stt).getByText("400 ms")).toBeInTheDocument()
    expect(within(stt).getByText("1,2 sn")).toBeInTheDocument()
    const service = within(screen.getByRole("table", { name: "Servis süreleri" }))
    const first = service.getByRole("row", { name: /^İlk ses TTS/ })
    expect(within(first).getAllByRole("cell").at(-1)).toHaveTextContent("—")
    const full = screen.getByRole("row", { name: /Seslendirmenin tamamı/ })
    expect(
      within(full)
        .getAllByRole("cell")
        .map((c) => c.textContent)
    ).toEqual(["—", "—", "2,4 sn"])
    const wait = screen.getByRole("row", { name: /^Bekleme/ })
    expect(
      within(wait)
        .getAllByRole("cell")
        .map((c) => c.textContent)
    ).toEqual(["1.800 ms", "—", "—"])
    expect(screen.queryByRole("row", { name: /^Toplam/ })).not.toBeInTheDocument()
    expect(screen.queryByText("7,2 sn")).not.toBeInTheDocument()
    expect(screen.getByRole("img", { name: "Bekleme süresinin aşamalara dağılımı" })).toBeInTheDocument()
    expect(screen.getByRole("img", { name: /Kullanıcı .* konuştu/ })).toBeInTheDocument()
    expect(screen.queryByText(/toplamlar ölçülmemiş/)).not.toBeInTheDocument()
  })

  it("eski görüşmede toplam yok: tire ve açıklama", () => {
    const old = {
      ...CALL,
      stt: { avg_ms: 300, max_ms: 400, total_ms: null },
      llm: { avg_ms: 900, max_ms: 1100, total_ms: null },
      tts: { avg_ms: 600, max_ms: 700, total_ms: null },
    } as VoiceCallDetail
    render(<CallMetrics call={old} />)
    expect(screen.getByText(/toplamlar ölçülmemiş.*ortalama ve en uzun/)).toBeInTheDocument()
    expect(screen.getByRole("img", { name: "Servis sürelerinin dağılımı" })).toBeInTheDocument()
    expect(screen.queryByText("Bekleme nereye gidiyor")).not.toBeInTheDocument()
  })

  it("bekleme kırılımı: parçalar sırasıyla, ms ve pay; en büyük pay yazılı, sıfır parça yok", () => {
    const parts = {
      endpointing_wait: 300,
      transcription: 400,
      turn_detection: 0,
      llm_inference: 1000,
      sentence_aggregation: 1300,
      speech_synthesis: 400,
      output_transport: 100,
      pipeline: 500,
    }
    // Kırılımın "toplamı" üst rakamla aynı aralık (latency_avg_ms), ayrı yuvarlanmış parça toplamı değil
    render(<CallMetrics call={{ ...CALL, latency_avg_ms: 4000, latency_parts: parts } as VoiceCallDetail} />)
    expect(screen.getByText("Bekleme nereye gidiyor")).toBeInTheDocument()
    expect(screen.getByText(/toplamı 4 sn\. En büyük pay: İlk cümleyi bekleme \(%33\)/)).toBeInTheDocument()
    const wait = screen.getByRole("row", { name: /İlk cümleyi bekleme/ })
    expect(within(wait).getByText("1.300 ms")).toBeInTheDocument()
    expect(screen.queryByRole("row", { name: /Söz sırası kararı/ })).not.toBeInTheDocument()
    expect(screen.getByRole("img", { name: "Bekleme kırılımı" })).toBeInTheDocument()
  })
})
