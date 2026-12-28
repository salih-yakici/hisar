/** Koşu durumunun rozeti: rapor ve geçmiş aynı haritayı kullanır. */
import type { StatusTone } from "@/components/shared/status-badge"
import { runStatusValues } from "@/lib/api-types.gen"
import { enumMap } from "@/lib/enum-map"
import { k } from "@/lib/i18n"

export const RUN_STATUS = enumMap(runStatusValues)<{ label: string; tone: StatusTone }>({
  queued: { label: k("Sırada"), tone: "neutral" },
  running: { label: k("Sürüyor"), tone: "warning" },
  done: { label: k("Bitti"), tone: "success" },
  failed: { label: k("Hata"), tone: "danger" },
  cancelled: { label: k("İptal edildi"), tone: "neutral" },
})
