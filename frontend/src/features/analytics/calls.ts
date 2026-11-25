/** Sesli görüşmeler (SES S6b): etiketler ve biçimler. Saf işlevler (test). Etiketler çeviri anahtarı (`t()` ile). */
import { checkOutResultAnyOf0Values, type components } from "@/lib/api-types.gen"
import { enumMap } from "@/lib/enum-map"
import { k } from "@/lib/i18n"
import type { VoiceCallStats } from "./types"
import { numberFormat, formatPercent } from "@/lib/format"
import { formatClock, lowerLocale } from "@/lib/format"
import { CHECK_TARGET } from "@/lib/health-thresholds"

type T = (key: string, options?: Record<string, unknown>) => string

export const END_REASONS: Record<string, string> = {
  client_left: k("Kullanıcı kapattı"),
  silence: k("Sessizlikte kapandı"),
  max_duration: k("Süre doldu"),
  error: k("Hata"),
}
// DZ6 (SON F1): İngilizce değer satırları eski değerlerin yanında; eski satırlar F3'te silinir
export const SENTIMENTS: Record<string, string> = {
  olumlu: k("Olumlu"),
  notr: k("Nötr"),
  olumsuz: k("Olumsuz"),
  positive: k("Olumlu"),
  neutral: k("Nötr"),
  negative: k("Olumsuz"),
}
/** Ton süzgecinin seçenekleri: sunucunun yazdığı değerler (SENTIMENTS'in anahtarları değil), üretilen tipe bağlı */
export const SENTIMENT_FILTERS = [
  "positive",
  "neutral",
  "negative",
] as const satisfies readonly components["schemas"]["Sentiment"][]

type Week = VoiceCallStats["weekly"][number]
/** Haftanın ton sayıları (DZ6 yeni alanlar; V4'te zorunlu olur, o zamana dek boş alan 0). */
export const weekMoods = (w: Week) => {
  const positive = w.positive ?? 0
  const neutral = w.neutral ?? 0
  const negative = w.negative ?? 0
  return { positive, neutral, negative, total: positive + neutral + negative }
}
export const CHECK_RESULTS = enumMap(checkOutResultAnyOf0Values)<string>({
  uydu: k("Uydu"),
  uymadi: k("Uymadı"),
  gecersiz: k("Geçersiz"),
  met: k("Uydu"),
  not_met: k("Uymadı"),
  not_applicable: k("Geçersiz"),
})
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

/** Süre: "42 sn", "3 dk 05 sn" (çeviriyle). */
export function formatSeconds(s: number | null | undefined, t: T): string {
  if (s == null) return "—"
  const total = Math.round(s)
  if (total < 60) return t("{{n}} sn", { n: total })
  return t("{{m}} dk {{s}} sn", { m: Math.floor(total / 60), s: String(total % 60).padStart(2, "0") })
}

/** Görüşmede an: "0:07", "12:30". */
export const clock = (ms: number) => formatClock(ms / 1000)

/** Oran (0–1) → yüzde, Türkçe biçim ("%24"). */
export function percent(v: number | null | undefined): string {
  return v == null ? "—" : formatPercent(v)
}

/** Hata kodunun aşaması (`stt:` · `llm:` · `tts:`); öneksiz kod "other". */
export function stageOf(code: string): string {
  const stage = code.split(":", 1)[0]
  return code.includes(":") && stage in STAGES ? stage : "other"
}

export const LATENCY_TARGET_MS = 2500 // kullanıcı susunca ilk ses hedefi (TL 2026-11-16; ölçüm: VAD + STT + LLM + TTS)

type Stats = VoiceCallStats

export type VoiceInsight = {
  id: "check" | "errors" | "latency" | "mood"
  tone: "up" | "down" | "warn" | "info"
  title: string
  text: string
  check?: string
}

/** Sesli görüşme bulguları: hedefin altındaki en zayıf kontrol maddesi, hata oranı ve baskın aşama, gecikme hedefi,
 * olumsuz tonun haftalık seyri. Eşik altında susar. */
export function voiceInsights(s: Stats, t: T): VoiceInsight[] {
  const out: VoiceInsight[] = []
  const judged = s.checks
    .map((c) => ({ c, rate: c.met + c.failed ? c.met / (c.met + c.failed) : null }))
    .filter((x): x is { c: Stats["checks"][number]; rate: number } => x.rate != null)
    .sort((a, b) => a.rate - b.rate)
  const weak = judged[0]
  if (weak && weak.rate < CHECK_TARGET) {
    out.push({
      id: "check",
      tone: "warn",
      title: t("“{{item}}” uyumu %{{p}}", { item: weak.c.item, p: Math.round(weak.rate * 100) }),
      text: t("Kontrol listesinin en zayıf maddesi; {{n}} görüşmede uyulmadı.", { n: weak.c.failed }),
      check: weak.c.item,
    })
  }
  if (s.calls >= 10 && (s.error_rate ?? 0) >= 0.03) {
    const stage = Object.entries(s.errors_by_stage).sort((a, b) => b[1] - a[1])[0]
    const errored = Object.values(s.errors_by_stage).reduce((a, b) => a + b, 0)
    out.push({
      id: "errors",
      tone: "down",
      title: t("Görüşmelerin %{{p}} kadarı hatayla bitti", { p: Math.round((s.error_rate ?? 0) * 100) }),
      text: stage
        ? t("Hataların çoğu {{stage}} aşamasında (%{{p}}).", {
            stage: lowerLocale(t(STAGES[stage[0]] ?? stage[0])),
            p: Math.round((stage[1] / Math.max(1, errored)) * 100),
          })
        : t("Hatalı görüşmelerin ayrıntısı listede."),
    })
  }
  const p50 = s.latency_pct.total?.p50_ms ?? s.avg_latency_ms
  if (p50 != null) {
    const ok = p50 <= LATENCY_TARGET_MS
    out.push({
      id: "latency",
      tone: ok ? "info" : "warn",
      title: ok ? t("Yanıt hızı hedefte") : t("Yanıt hızı hedefin üstünde"),
      text: t("Kullanıcı susunca ilk ses tipik olarak {{n}} sn (hedef 2,5 sn).", {
        n: numberFormat({ maximumFractionDigits: 1 }).format(p50 / 1000),
      }),
    })
  }
  const w = s.weekly.filter((x) => weekMoods(x).total >= 5)
  if (w.length >= 2) {
    const neg = (x: Stats["weekly"][number]) => weekMoods(x).negative / weekMoods(x).total
    const a = neg(w[0])
    const b = neg(w[w.length - 1])
    if (Math.abs(b - a) >= 0.05) {
      out.push({
        id: "mood",
        tone: b < a ? "up" : "down",
        title: b < a ? t("Olumsuz ton azalıyor") : t("Olumsuz ton artıyor"),
        text: t("Olumsuz görüşmeler %{{a}} → %{{b}}.", { a: Math.round(a * 100), b: Math.round(b * 100) }),
      })
    }
  }
  return out
}
