import { k, translate } from "@/lib/i18n"
import type { DocumentItem, DocumentStatus } from "./types"
import type { StatusTone } from "@/components/shared/status-badge"

/** label: çeviri anahtarı — gösterirken t(label). */
export const STATUS: Record<DocumentStatus, { label: string; tone: StatusTone }> = {
  pending: { label: k("Sırada"), tone: "neutral" },
  processing: { label: k("İşleniyor"), tone: "warning" },
  ready: { label: k("Hazır"), tone: "success" },
  failed: { label: k("İşlenemedi"), tone: "danger" },
}

/** "işleniyor" yetmez (docs/11): sıradaki yeri söyle. */
export function statusDetail(d: Pick<DocumentItem, "status" | "queue_position">): string | null {
  if (d.status === "pending" && d.queue_position != null) {
    return d.queue_position === 1
      ? translate("Sıradaki")
      : translate("Önünde {{count}} doküman var", { count: d.queue_position - 1 })
  }
  return null
}

export const hasActiveDocuments = (docs: DocumentItem[]) =>
  docs.some((d) => d.status === "pending" || d.status === "processing")
