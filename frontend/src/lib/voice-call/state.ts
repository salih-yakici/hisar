/** Sesli görüşme (SES S6) durum yardımcıları: canlı yazı, tur ölçümleri, bağlantı hatası metni. Saf işlevler (test). */
import type { BotOutputData, PipecatMetricsData } from "@pipecat-ai/client-js"
import type { ChatReply, ChatStepRef } from "@/lib/chat/types"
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

/** Asistanın `bot-output` iletisinden ekrana yazılacak metin (RTVI 2.x). Pipecat seslendirilen her cümle için önce
 * `spoken_status: "new"` (seslendirme öncesi), sonra aynı `segment_id` ile `"completed"` gönderir: yalnızca
 * `completed` yazılır (metin sesle eşzamanlı; araya girilip söylenmeyen cümle yazılmaz), seslendirilmeyecek metin tek
 * `new` iletisiyle gelir. Aynı cümle ikinci kez yazılmaz. */
export function botSegmentText(d: BotOutputData, seen: Set<number>): string | null {
  const spoken = d.will_be_spoken ?? d.spoken ?? true
  if (spoken && d.spoken_status !== "completed") return null
  if (d.segment_id !== undefined) {
    if (seen.has(d.segment_id)) return null
    seen.add(d.segment_id)
  }
  return d.text
}

/** Sesli görüşmede koşunun çalışma paneli durumu (Playground): yazı modundaki `ChatActivity` ile aynı biçim. */
export type VoiceRun = { pending: boolean; failed: boolean; steps: ChatStepRef[]; reply: ChatReply | null }

export const VOICE_RUN_IDLE: VoiceRun = { pending: false, failed: false, steps: [], reply: null }

/** voice-agent'ın koşu olayı (RTVI sunucu mesajı, `type: "hisar-run"`): başta adımlar sıfırlanır, adımlar canlı eklenir,
 * sonda cevabın adımları ve kaynakları gelir. Başka bir ileti: `null` (durum değişmez). */
export function nextVoiceRun(prev: VoiceRun, data: unknown): VoiceRun | null {
  if (!data || typeof data !== "object") return null
  const m = data as { type?: unknown; event?: unknown; step?: ChatStepRef; reply?: Partial<ChatReply> }
  if (m.type !== "hisar-run") return null
  switch (m.event) {
    case "start":
      return { pending: true, failed: false, steps: [], reply: null }
    case "step":
      return m.step && typeof m.step.tool === "string" ? { ...prev, steps: [...prev.steps, m.step] } : null
    case "done": {
      const r = m.reply ?? {}
      const reply: ChatReply = {
        ...r,
        answer: typeof r.answer === "string" ? r.answer : "",
        duration_ms: typeof r.duration_ms === "number" ? r.duration_ms : 0,
        sources: Array.isArray(r.sources) ? r.sources : [],
        steps: Array.isArray(r.steps) ? r.steps : prev.steps,
      }
      return { pending: false, failed: false, steps: reply.steps, reply }
    }
    case "failed":
      return { ...prev, pending: false, failed: true }
    default:
      return null
  }
}
