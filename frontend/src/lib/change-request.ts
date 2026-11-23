import type { components } from "@/lib/api-types.gen"
import { translate } from "@/lib/i18n"

export const changeRequestKeys = {
  all: ["change-requests"] as const,
}

/** Dört göz (ADR-052): bayrak açıkken işlem uygulanmaz, uç 202 + istek döner. */
export type ChangeRequest = components["schemas"]["ChangeRequestOut"]
export type PendingApproval = { change_request: ChangeRequest }

export function isPendingApproval(value: unknown): value is PendingApproval {
  return typeof value === "object" && value !== null && "change_request" in value
}

/** Bildirim metni: işlem onaya gitti, başka bir yönetici onaylayınca uygulanır. */
export const pendingApprovalMessage = () =>
  translate("Onaya gönderildi: başka bir yönetici onaylayınca uygulanır. Durumu Onay istekleri sayfasında izle.")
