/** Görev koşusu durumunun tek tanımı (yoklama, döküm ve geçmiş satırı aynı kuralı okur). */
import type { components } from "@/lib/api-types.gen"

type RunStatus = components["schemas"]["AgentRunStatus"]

/** Koşu sürüyor: sırada ya da çalışıyor (cevap henüz yok, yoklama hızlı). */
export const isLive = (status: RunStatus | null | undefined): boolean => status === "queued" || status === "running"

/** Koşu bitmedi: sürüyor ya da onay bekliyor (geçmişte satır açık gelir). */
export const isUnfinished = (status: RunStatus | null | undefined): boolean =>
  isLive(status) || status === "requires_action"
