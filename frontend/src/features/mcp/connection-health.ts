/** Bağlantı ve uç sağlığı (ARC, Kabul 4): etiketler, neden metinleri, liste özeti. */
import { healthStatusValues } from "@/lib/api-types.gen"
import type { components } from "@/lib/api-types.gen"
import { enumMap } from "@/lib/enum-map"
import { formatRelative, formatSeconds, numberFormat } from "@/lib/format"
import { k, translate } from "@/lib/i18n"
import { lookup } from "@/lib/lookup"
import type { McpConnection } from "@/features/mcp/types"

export type Health = components["schemas"]["ApiOperationHealthOut"]

export const HEALTH = enumMap(healthStatusValues)<{
  label: string
  tone: "success" | "warning" | "danger" | "neutral"
}>({
  ok: { label: k("Çalışıyor"), tone: "success" },
  slow: { label: k("Yavaş"), tone: "warning" },
  unreachable: { label: k("Ulaşılamıyor"), tone: "danger" },
  auth_failed: { label: k("Kimlik bilgisi geçersiz"), tone: "danger" },
  unknown: { label: k("Henüz denenmedi"), tone: "neutral" },
})

/** Sunucunun kısa neden kodları (`HealthReason`); tip düz metin, bilinmeyen kod gösterilmez. */
const REASONS: Record<string, string> = {
  rejected: k("Sistem kimlik bilgisini reddetti. Süresi dolmuş olabilir; “Kimlik bilgisi”ni güncelle."),
  server_error: k("Sistem hata döndürdü. Sürerse sistemin yöneticisine haber ver."),
  timeout: k("Sistem zamanında yanıt vermedi."),
  connect_failed: k("Sisteme bağlanılamadı. Adresi ve sistemin açık olduğunu kontrol et."),
  example_rejected: k("Sistem cevap verdi ama örnek değeri kabul etmedi. Uçtaki örnek değeri düzelt."),
  example_missing: k("Zorunlu bir parametrenin örnek değeri yok; uca ekleyince denetlenir."),
  example_invalid: k("Örnek değerle istek kurulamadı. Uçtaki örnek değeri düzelt."),
}
export const reasonText = (reason: string | null | undefined) => {
  const key = lookup(REASONS, reason)
  return key === undefined ? null : translate(key)
}

const SECOND = 1000
/** "2 dk. önce, 240 ms"; hiç ölçülmediyse `null`. */
export function measuredText({ checked_at, latency_ms }: Health): string | null {
  if (!checked_at) return null
  const when = formatRelative(checked_at)
  if (latency_ms === null) return when
  const latency =
    latency_ms < SECOND
      ? translate("{{n}} ms", { n: numberFormat().format(latency_ms) })
      : translate("{{n}} sn", { n: formatSeconds(latency_ms) })
  return `${when}, ${latency}`
}

/** Denetlenebilir: onaylı ve kurulu (sunucu ötekini reddeder). */
export const isActive = (c: McpConnection) => c.status === "approved" && c.provision_status === "ready"
/** Durumu kuruma ait: kişisel hesapla çalışanın sağlığı ölçülmez (ARC karar 7). */
export const hasSharedHealth = (c: McpConnection) => isActive(c) && c.identity_mode !== "user"

/** Listenin özeti: durum başına bağlantı sayısı; bildirilmeyen durum denenmemiş sayılır. */
export function healthCounts(connections: McpConnection[]): ReadonlyMap<Health["status"], number> {
  const counts = new Map<Health["status"], number>()
  for (const c of connections.filter(hasSharedHealth)) {
    const status = c.health?.status ?? "unknown"
    counts.set(status, (counts.get(status) ?? 0) + 1)
  }
  return counts
}
