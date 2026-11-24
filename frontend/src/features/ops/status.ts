import { enumMap } from "@/lib/enum-map"
import { k } from "@/lib/i18n"
import { lookup } from "@/lib/lookup"
import { tenantStatusValues } from "@/lib/ops-api-types.gen"
import type { StatusTone } from "@/components/shared/status-badge"

/** Kurum durumu: etiket, ton ve süzgeçteki sıra (`rank` küçükten büyüğe; yeni durum tek satır ister). */
export const STATUS = enumMap(tenantStatusValues)<{ label: string; tone: StatusTone; rank: number }>({
  pending_approval: { label: k("Onay bekliyor"), tone: "warning", rank: 3 },
  provisioning: { label: k("Kurulum yarıda"), tone: "warning", rank: 4 },
  active: { label: k("Etkin"), tone: "success", rank: 1 },
  suspended: { label: k("Askıda"), tone: "danger", rank: 2 },
  rejected: { label: k("Reddedildi"), tone: "neutral", rank: 5 },
})

export const statusOf = (s: string) => lookup(STATUS, s) ?? { label: s, tone: "neutral" as const }
