/** Sesli görüşmeler (SES S6b): etiketler ve biçimler. Saf işlevler (test). Etiketler çeviri anahtarı (`t()` ile). */
import { k } from "@/lib/i18n"
import { numberFormat } from "@/lib/format"

export const END_REASONS: Record<string, string> = {
  client_left: k("Kullanıcı kapattı"),
  silence: k("Sessizlikte kapandı"),
  max_duration: k("Süre doldu"),
  error: k("Hata"),
}
export const SENTIMENTS: Record<string, string> = { olumlu: k("Olumlu"), notr: k("Nötr"), olumsuz: k("Olumsuz") }
export const CHECK_RESULTS: Record<string, string> = { uydu: k("Uydu"), uymadi: k("Uymadı"), gecersiz: k("Geçersiz") }
export const STAGES: Record<string, string> = {
  stt: k("Yazıya dökme"),
  llm: k("Yanıt"),
  tts: k("Seslendirme"),
  other: k("Diğer"),
}
export const ANALYSIS: Record<string, string> = {
  none: k("Analiz yok"),
  pending: k("Analiz sürüyor"),
  done: k("Analiz edildi"),
  failed: k("Analiz başarısız"),
  skipped: k("Kullanıcı konuşmadı"),
}

type T = (key: string, options?: Record<string, unknown>) => string

/** Süre: "42 sn", "3 dk 05 sn" (çeviriyle). */
export function formatSeconds(s: number | null | undefined, t: T): string {
  if (s == null) return "—"
  const total = Math.round(s)
  if (total < 60) return t("{{n}} sn", { n: total })
  return t("{{m}} dk {{s}} sn", { m: Math.floor(total / 60), s: String(total % 60).padStart(2, "0") })
}

/** Görüşmede an: "0:07", "12:30". */
export function clock(ms: number): string {
  const total = Math.floor(ms / 1000)
  return `${Math.floor(total / 60)}:${String(total % 60).padStart(2, "0")}`
}

/** Oran (0–1) → yüzde, Türkçe biçim ("%24"). */
export function percent(v: number | null | undefined): string {
  return v == null ? "—" : numberFormat({ style: "percent", maximumFractionDigits: 0 }).format(v)
}

/** Hata kodunun aşaması (`stt:` · `llm:` · `tts:`); öneksiz kod "other". */
export function stageOf(code: string): string {
  const stage = code.split(":", 1)[0]
  return code.includes(":") && stage in STAGES ? stage : "other"
}
