/** Bağlantı durum etiketleri ve kurumun kendi API köprüsünün katalog adı. */
import { connectionStatusValues, provisionStatusValues } from "@/lib/api-types.gen"
import { enumMap } from "@/lib/enum-map"
import { k } from "@/lib/i18n"
import type { McpConnection } from "@/features/mcp/types"

/** Katalogdaki "kendi MCP sunucun" kartı: ayrı seçenek olarak sunulur, hazır sistem listesinde tekrar edilmez. */
export const OWN_SERVER = "org-api"
export const STATUS = enumMap(connectionStatusValues)<{ label: string; tone: "warning" | "success" | "danger" }>({
  pending: { label: k("Onay bekliyor"), tone: "warning" },
  approved: { label: k("Onaylandı"), tone: "success" },
  rejected: { label: k("Reddedildi"), tone: "danger" },
})
/** Açılış saga'sı (DZ3 A3): sunucu kurulurken ya da kurulamadıysa onay durumunun yerine bu etiket. */
// `ready` dışarıda: kurulmuş bağlantıda onay durumu (STATUS) gösterilir; yeni kurulum durumu satır ister
export const PROVISION = enumMap(provisionStatusValues)<
  { label: string; tone: "warning" | "danger" },
  Exclude<McpConnection["provision_status"], "ready">
>({
  provisioning: { label: k("Kuruluyor"), tone: "warning" },
  failed: { label: k("Kurulamadı"), tone: "danger" },
})

/** İşlem asistanlara açık mı (okuma ya da onaylı yazma listesinde). */
export const isOpenTool = (c: Pick<McpConnection, "enabled_tools" | "write_tools">, name: string) =>
  c.enabled_tools.includes(name) || (c.write_tools ?? []).includes(name)
