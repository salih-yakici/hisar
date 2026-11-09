/** Sesli dene (SES S6) durum yardımcıları: canlı yazı, tur ölçümleri, bağlantı hatası metni. Saf işlevler (test). */
import type { PipecatMetricsData } from "@pipecat-ai/client-js"
import { k } from "@/lib/i18n"

export type Line = { who: "user" | "bot"; text: string }

/** Kullanıcının sözü yeni satır; asistanın parçaları (cümle cümle) son asistan satırına eklenir. */
export function appendLine(lines: Line[], who: Line["who"], text: string, max = 40): Line[] {
  const clean = text.trim()
  if (!clean) return lines
  const last = lines[lines.length - 1]
  const next =
    who === "bot" && last?.who === "bot"
      ? [...lines.slice(0, -1), { who, text: `${last.text} ${clean}` }]
      : [...lines, { who, text: clean }]
  return next.slice(-max)
}

export type TurnMetrics = { stt?: number; llm?: number; tts?: number }

/** Pipecat ölçümleri (saniye) → ms: yazıya dökme süresi (HisarSTT işleme), yanıtın ilk parçası (HisarAgent ilk bayt),
 * ilk ses (HisarTTS ilk bayt). Diğer işlemcilerin ölçümleri yok sayılır. */
export function mergeMetrics(prev: TurnMetrics, data: PipecatMetricsData): TurnMetrics {
  const next = { ...prev }
  const ms = (v: number) => Math.round(v * 1000)
  // Pipecat görüşme başında her işlemci için 0 gönderir: ölçüm değil, yok sayılır
  const real = (list: PipecatMetricsData["ttfb"]) => (list ?? []).filter((m) => m.value > 0)
  for (const m of real(data.processing)) if (m.processor.startsWith("HisarSTT")) next.stt = ms(m.value)
  for (const m of real(data.ttfb)) {
    if (m.processor.startsWith("HisarAgent")) next.llm = ms(m.value)
    else if (m.processor.startsWith("HisarTTS")) next.tts = ms(m.value)
  }
  return next
}

/** Bağlantı kapanış kodu (voice-agent, docs/03) → ne yapılacağını söyleyen metin. */
export function closeMessage(code: number | undefined): string {
  switch (code) {
    case 4401:
      return k("Görüşme bileti geçersiz ya da süresi doldu. Görüşmeyi yeniden başlat.")
    case 4429:
      return k("Kurumunda eşzamanlı sesli görüşme sınırı dolu. Bir görüşme bitince tekrar dene.")
    case 4503:
      return k("Ses servisi şu an dolu. Biraz sonra tekrar dene.")
    default:
      return k("Ses servisiyle bağlantı kesildi. Görüşmeyi yeniden başlat.")
  }
}

/** Sunucunun `closed:<kod>` hata iletisinden kodu çıkarır. */
export function closeCodeOf(message: string | undefined): number | undefined {
  const m = /^closed:(\d+)$/.exec(message ?? "")
  return m ? Number(m[1]) : undefined
}

/** Sunucunun ses hattı hatası (`stt:<kod>` · `tts:<kod>`, voice-service'in hata kodu) → kod; diğerleri yok sayılır. */
export function serviceErrorCode(message: string | undefined): string | undefined {
  return /^(?:stt|tts):([a-z0-9_]{1,60})$/.exec(message ?? "")?.[1]
}
