import { formatDateTime } from "@/lib/format"
import { k, translate } from "@/lib/i18n"
import type { RunDetail } from "./types"

/** Koşunun nasıl bittiği (ADR-050). */
export const FINISHES = {
  answered: { label: k("Cevaplandı"), tone: "success" },
  not_found: { label: k("Bulunamadı"), tone: "neutral" },
  approval: { label: k("Onay bekliyor"), tone: "neutral" },
  turn_limit: { label: k("Tur sınırı"), tone: "warning" },
  empty: { label: k("Boş cevap"), tone: "danger" },
  error: { label: k("Hata"), tone: "danger" },
  cancelled: { label: k("Durduruldu"), tone: "neutral" },
} as const

export const CHANNELS: Record<string, string> = {
  portal: k("Portal sohbeti"),
  api: k("API"),
  embed: k("Gömülü pencere"),
  eval: k("Değerlendirme"),
  preview: k("Önizleme"),
  voice: k("Sesli görüşme"),
  task: k("Görev"),
}

/** Başlatanın dış kişi olduğu kanallar: kimliği gösterilmez, satır hiç çıkmaz (KAY K3). */
const OUTSIDE = new Set<string>(["api", "embed", "voice"])

/** Koşu ekranının başlık altı: ne zaman, nereden, kim başlattı. */
export function runIntro(run: RunDetail): string {
  const name = run.started_by?.email ?? translate("Kişi bilgisi yok")
  return [
    formatDateTime(run.started_at),
    translate(CHANNELS[run.channel] ?? run.channel),
    !OUTSIDE.has(run.channel) && translate("Koşuyu başlatan: {{name}}", { name }),
  ]
    .filter(Boolean)
    .join(" · ")
}

/** Model cevabının sorunu ve yeniden deneme / yedek nedeni. */
export const PROBLEMS: Record<string, string> = {
  empty: k("boş cevap"),
  invalid_args: k("geçersiz araç argümanı"),
  empty_final: k("tur sınırında boş cevap"),
  gateway_unavailable: k("model servisine ulaşılamadı"),
  model_timeout: k("model zaman aşımı"),
}

export const TOOL_ERRORS: Record<string, string> = {
  unreachable: k("ulaşılamadı"),
  tool_error: k("hata döndü"),
  timeout: k("zaman aşımı"),
  failed: k("başarısız"),
  rejected: k("kullanıcı vazgeçti"),
  policy_denied: k("kurum kuralı engelledi"),
}

export const finishOf = (r: { finish?: string | null; outcome: string }) =>
  r.finish ?? (r.outcome === "error" ? "error" : r.outcome)
