/** Hız ölçüleri: ana ekran aşama tablosu (ortalama, p50, p95, görüşme başına toplam; p50 / p95 açıklaması klavyeyle
 * erişilir), görüşme detayında aşama ortalaması, en yavaş ve toplam; toplamı olmayan eski görüşmede açıklama. */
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
    expect(within(total).getByText("7,2 sn")).toBeInTheDocument()
    expect(screen.getByRole("button", { name: "p50 nedir?" })).toBeInTheDocument()
    expect(screen.getByRole("button", { name: "p95 nedir?" })).toBeInTheDocument()
  })

  it("görüşme detayı: aşama ortalaması, en yavaş, bu görüşmedeki toplam; konuşma payı", () => {
    render(<CallMetrics call={CALL} />)
    const stt = screen.getByRole("row", { name: /Sesi yazıya dökme/ })
    expect(within(stt).getByText("300 ms")).toBeInTheDocument()
    expect(within(stt).getByText("400 ms")).toBeInTheDocument()
    expect(within(stt).getByText("1,2 sn")).toBeInTheDocument()
    expect(screen.getByRole("row", { name: /^Toplam/ })).toHaveTextContent("7,2 sn")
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
    expect(screen.getByText(/toplamlar ölçülmemiş/)).toBeInTheDocument()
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
    render(<CallMetrics call={{ ...CALL, latency_parts: parts } as VoiceCallDetail} />)
    expect(screen.getByText("Bekleme nereye gidiyor")).toBeInTheDocument()
    expect(screen.getByText(/toplamı 4 sn\. En büyük pay: İlk cümleyi bekleme \(%33\)/)).toBeInTheDocument()
    const wait = screen.getByRole("row", { name: /İlk cümleyi bekleme/ })
    expect(within(wait).getByText("1.300 ms")).toBeInTheDocument()
    expect(screen.queryByRole("row", { name: /Söz sırası kararı/ })).not.toBeInTheDocument()
    expect(screen.getByRole("img", { name: "Bekleme kırılımı" })).toBeInTheDocument()
  })
})
