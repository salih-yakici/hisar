/** Sesli görüşme yardımcıları: canlı yazı birleştirme, ölçümlerin ms'ye çevrilmesi, kapanış kodu metni. */
import { describe, expect, it } from "vitest"

import {
  appendLine,
  botSegmentText,
  closeCodeOf,
  closeMessage,
  mergeMetrics,
  nextVoiceRun,
  serviceErrorCode,
  VOICE_RUN_IDLE,
} from "./state"
import { chatStep } from "@/test/fixtures/chat"

describe("sesli dene", () => {
  it("asistanın cümleleri tek satırda birleşir, kullanıcı her sözde yeni satır", () => {
    let l = appendLine([], "user", " Fatura ne zaman? ")
    l = appendLine(l, "bot", "Ayın beşinde.")
    l = appendLine(l, "bot", "Başka bir şey?")
    l = appendLine(l, "user", "   ")
    l = appendLine(l, "user", "Hayır")
    expect(l).toEqual([
      { who: "user", text: "Fatura ne zaman?" },
      { who: "bot", text: "Ayın beşinde. Başka bir şey?" },
      { who: "user", text: "Hayır" },
    ])
    expect(appendLine(l, "user", "x", 2)).toHaveLength(2)
  })

  it("yalnızca Hisar işlemcilerinin ölçümleri ms olarak alınır", () => {
    const m = mergeMetrics(
      { tts: 700 },
      {
        processing: [
          { processor: "HisarSTT#0", value: 0.4204 },
          { processor: "LLMUserAggregator#0", value: 9 },
        ],
        ttfb: [{ processor: "HisarAgent#0", value: 0.9 }],
      }
    )
    expect(m).toEqual({ stt: 420, llm: 900, tts: 700 })
    // Görüşme başındaki sıfırlar ölçüm sayılmaz
    expect(mergeMetrics({}, { ttfb: [{ processor: "HisarAgent#0", value: 0 }] })).toEqual({})
  })

  it("kapanış kodu ne yapılacağını söyler", () => {
    expect(closeCodeOf("closed:4429")).toBe(4429)
    expect(closeCodeOf("websocket error")).toBeUndefined()
    expect(closeMessage(4429)).toContain("eşzamanlı")
    expect(closeMessage(4401)).toContain("yeniden başlat")
    expect(closeMessage(1006)).toContain("bağlantı kesildi")
  })

  it("ses hattı hatası kodu çıkarılır, iç ayrıntı gösterilmez", () => {
    expect(serviceErrorCode("tts:budget_exceeded")).toBe("budget_exceeded")
    expect(serviceErrorCode("stt:invalid_api_key")).toBe("invalid_api_key")
    expect(serviceErrorCode("TTS context abc completed with no audio")).toBeUndefined()
  })

  it("seslendirilen cümle bir kez, seslendirme bitince yazılır", () => {
    const seen = new Set<number>()
    const text = "Ben Hisar platformunda çalışan bir yapay zekâ asistanıyım."
    expect(botSegmentText({ text, will_be_spoken: true, spoken_status: "new", segment_id: 7 }, seen)).toBeNull()
    expect(botSegmentText({ text, will_be_spoken: true, spoken_status: "completed", segment_id: 7 }, seen)).toBe(text)
    expect(botSegmentText({ text, will_be_spoken: true, spoken_status: "completed", segment_id: 7 }, seen)).toBeNull()
    // Seslendirilmeyecek metin tek "new" iletisiyle gelir
    expect(botSegmentText({ text: "kod", will_be_spoken: false, spoken_status: "new", segment_id: 8 }, seen)).toBe(
      "kod"
    )
  })
})

describe("sesli koşunun çalışma paneli", () => {
  it("başta sıfırlanır, adımlar canlı eklenir, sonda cevabın adımları ve kaynakları; başka ileti yok sayılır", () => {
    const step = chatStep({ tool: "search_documents" })
    let run = nextVoiceRun({ ...VOICE_RUN_IDLE, steps: [step] }, { type: "hisar-run", event: "start" })!
    expect(run).toEqual({ pending: true, failed: false, steps: [], reply: null })
    run = nextVoiceRun(run, { type: "hisar-run", event: "step", step })!
    expect(run.steps).toEqual([step])
    expect(nextVoiceRun(run, { type: "llm-with-backend" })).toBeNull()
    expect(nextVoiceRun(run, "x")).toBeNull()
    const source = { n: 1, document_id: "d", filename: "izin.md", heading_path: [], page_from: null }
    run = nextVoiceRun(run, { type: "hisar-run", event: "done", reply: { answer: "On dört gün.", sources: [source] } })!
    expect(run.pending).toBe(false)
    expect(run.reply?.sources).toEqual([source])
    expect(run.steps).toEqual([step]) // cevapta adım yoksa canlı adımlar kalır
    const failed = nextVoiceRun({ ...run, pending: true }, { type: "hisar-run", event: "failed", code: "x" })!
    expect(failed).toMatchObject({ pending: false, failed: true })
  })
})
