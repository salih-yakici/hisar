/** Bağlantı durum etiketleri ve kurumun kendi API köprüsünün katalog adı. */
import { k } from "@/lib/i18n"
import type { McpConnection } from "../../types"

/** Katalogdaki "kendi MCP sunucun" kartı: ayrı seçenek olarak sunulur, hazır sistem listesinde tekrar edilmez. */
export const OWN_SERVER = "kurum-api"
export const STATUS: Record<McpConnection["status"], { label: string; tone: "warning" | "success" | "danger" }> = {
  pending: { label: k("Onay bekliyor"), tone: "warning" },
  approved: { label: k("Onaylandı"), tone: "success" },
  rejected: { label: k("Reddedildi"), tone: "danger" },
}
