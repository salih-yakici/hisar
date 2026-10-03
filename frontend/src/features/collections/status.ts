import type { DocumentItem, DocumentStatus } from "./types"

type Tone = "success" | "warning" | "danger" | "neutral"

export const STATUS: Record<DocumentStatus, { label: string; tone: Tone }> = {
  pending: { label: "Sırada", tone: "neutral" },
  processing: { label: "İşleniyor", tone: "warning" },
  ready: { label: "Hazır", tone: "success" },
  failed: { label: "İşlenemedi", tone: "danger" },
}

/** "işleniyor" yetmez (docs/11): sıradaki yeri söyle. */
export function statusDetail(d: Pick<DocumentItem, "status" | "queue_position">): string | null {
  if (d.status === "pending" && d.queue_position != null) {
    return d.queue_position === 1 ? "Sıradaki" : `Önünde ${d.queue_position - 1} doküman var`
  }
  return null
}

export const hasActiveDocuments = (docs: DocumentItem[]) =>
  docs.some((d) => d.status === "pending" || d.status === "processing")
