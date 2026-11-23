import { k } from "@/lib/i18n"
import type { TenantStatus } from "./types"
import type { StatusTone } from "@/components/shared/status-badge"

export const STATUS: Record<TenantStatus, { label: string; tone: StatusTone }> = {
  pending_approval: { label: k("Onay bekliyor"), tone: "warning" },
  provisioning: { label: k("Kurulum yarıda"), tone: "warning" },
  active: { label: k("Etkin"), tone: "success" },
  suspended: { label: k("Askıda"), tone: "danger" },
  rejected: { label: k("Reddedildi"), tone: "neutral" },
}

export const statusOf = (s: string) => STATUS[s as TenantStatus] ?? { label: s, tone: "neutral" as const }
