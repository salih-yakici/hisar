/**
 * Müşteriye gösterilen kısıtlar (docs/11). Yalnızca kiracı kapsamındakiler; platform iç
 * ayarları (GPU, giriş sınırı…) gösterilmez. Sıra = ekrandaki sıra.
 */
import { formatNumber } from "@/lib/format"

type Unit = "count" | "tokens" | "bytes" | "per_minute" | "per_hour" | "per_day" | "seconds"

export const VISIBLE_LIMITS: { key: string; label: string; unit: Unit }[] = [
  { key: "request_output_tokens", label: "İstek başına çıktı", unit: "tokens" },
  { key: "request_input_tokens", label: "İstek başına girdi", unit: "tokens" },
  { key: "keys_per_tenant", label: "API anahtarı", unit: "count" },
  { key: "key_create_per_day", label: "Günlük anahtar oluşturma", unit: "per_day" },
  { key: "users_per_tenant", label: "Kullanıcı", unit: "count" },
  { key: "invites_per_day", label: "Günlük davet", unit: "per_day" },
  { key: "agent_calls_per_minute", label: "Asistan çağrısı", unit: "per_minute" },
  { key: "agent_concurrency", label: "Eşzamanlı asistan", unit: "count" },
  { key: "search_per_minute", label: "Doküman araması", unit: "per_minute" },
  { key: "collections_per_tenant", label: "Koleksiyon", unit: "count" },
  { key: "documents_per_collection", label: "Koleksiyon başına doküman", unit: "count" },
  { key: "document_max_bytes", label: "Doküman boyutu", unit: "bytes" },
  { key: "upload_per_hour", label: "Saatlik yükleme", unit: "per_hour" },
]

export function formatLimit(value: number, unit: Unit): string {
  switch (unit) {
    case "tokens":
      return `${formatNumber(value)}\u00a0token`
    case "bytes":
      return `${formatNumber(Math.round(value / 1024 / 1024))}\u00a0MB`
    case "per_minute":
      return `${formatNumber(value)}\u00a0/\u00a0dakika`
    case "per_hour":
      return `${formatNumber(value)}\u00a0/\u00a0saat`
    case "per_day":
      return `${formatNumber(value)}\u00a0/\u00a0gün`
    case "seconds":
      return `${formatNumber(value)}\u00a0sn`
    default:
      return formatNumber(value)
  }
}

export function visibleLimits(limits: Record<string, number>) {
  return VISIBLE_LIMITS.filter((l) => l.key in limits).map((l) => ({ ...l, value: formatLimit(limits[l.key], l.unit) }))
}
