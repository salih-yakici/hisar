/** Bağlantı durum etiketleri ve kurumun kendi API köprüsünün katalog adı. */
import { k } from "@/lib/i18n"
import type { McpConnection } from "@/features/mcp/types"

/** Katalogdaki "kendi MCP sunucun" kartı: ayrı seçenek olarak sunulur, hazır sistem listesinde tekrar edilmez. */
export const OWN_SERVER = "org-api"
export const STATUS: Record<McpConnection["status"], { label: string; tone: "warning" | "success" | "danger" }> = {
  pending: { label: k("Onay bekliyor"), tone: "warning" },
  approved: { label: k("Onaylandı"), tone: "success" },
  rejected: { label: k("Reddedildi"), tone: "danger" },
}
/** Açılış saga'sı (DZ3 A3): sunucu kurulurken ya da kurulamadıysa onay durumunun yerine bu etiket. */
export const PROVISION: Record<
  Exclude<McpConnection["provision_status"], "ready">,
  { label: string; tone: "warning" | "danger" }
> = {
  provisioning: { label: k("Kuruluyor"), tone: "warning" },
  failed: { label: k("Kurulamadı"), tone: "danger" },
}
