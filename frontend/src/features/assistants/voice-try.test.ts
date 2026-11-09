/** Sesli dene yardımcıları: canlı yazı birleştirme, ölçümlerin ms'ye çevrilmesi, kapanış kodu metni. */
import { describe, expect, it } from "vitest"

import { appendLine, closeCodeOf, closeMessage, mergeMetrics, serviceErrorCode } from "./voice-try"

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
})
