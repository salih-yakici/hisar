/** Kurum SSO'su (ADR-034): durum ve sağlayıcı etiketleri — portal sihirbazı ve operatör konsolu ortak. */
import { ssoConfigOutProviderValues } from "@/lib/api-types.gen"
import { enumMap } from "@/lib/enum-map"
import { k } from "@/lib/i18n"
import type { StatusTone } from "@/components/shared/status-badge"

type SsoStatus =
  "none" | "draft" | "submitted" | "rejected" | "approved" | "live" | "live_pending" | "live_draft" | "disabled"

const SSO_STATUS: Record<SsoStatus, { label: string; tone: StatusTone }> = {
  none: { label: k("Kurulmadı"), tone: "neutral" },
  draft: { label: k("Taslak"), tone: "neutral" },
  submitted: { label: k("Onay bekliyor"), tone: "warning" },
  rejected: { label: k("Reddedildi"), tone: "danger" },
  approved: { label: k("Etkin"), tone: "success" },
  live: { label: k("Etkin"), tone: "success" },
  live_pending: { label: k("Etkin · değişiklik onayda"), tone: "warning" },
  live_draft: { label: k("Etkin · değişiklik gönderilmedi"), tone: "warning" },
  disabled: { label: k("Kapalı"), tone: "neutral" },
}

export const SSO_PROVIDERS = enumMap(ssoConfigOutProviderValues)<string>({
  entra: k("Microsoft Entra ID"),
  adfs: k("AD FS"),
  google: k("Google Workspace"),
  okta: k("Okta"),
  other: k("Diğer"),
})

export type SsoProvider = keyof typeof SSO_PROVIDERS

export function ssoStatus(value: string): { label: string; tone: StatusTone } {
  return SSO_STATUS[value as SsoStatus] ?? SSO_STATUS.none
}
