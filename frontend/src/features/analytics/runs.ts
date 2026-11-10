import { k } from "@/lib/i18n"

/** Koşunun nasıl bittiği (ADR-050). */
export const FINISHES: Record<string, { label: string; tone: "success" | "warning" | "danger" | "neutral" }> = {
  answered: { label: k("Cevaplandı"), tone: "success" },
  not_found: { label: k("Bulunamadı"), tone: "neutral" },
  approval: { label: k("Onay bekliyor"), tone: "neutral" },
  turn_limit: { label: k("Tur sınırı"), tone: "warning" },
  empty: { label: k("Boş cevap"), tone: "danger" },
  error: { label: k("Hata"), tone: "danger" },
  cancelled: { label: k("Durduruldu"), tone: "neutral" },
}

export const CHANNELS: Record<string, string> = {
  portal: k("Portal sohbeti"),
  api: k("API"),
  embed: k("Gömülü pencere"),
  eval: k("Değerlendirme"),
  preview: k("Önizleme"),
  voice: k("Sesli görüşme"),
  task: k("Görev"),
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
