import type { AssistantHealth } from "./types"
import { ERROR_RATE, MIN_SAMPLE, NOT_FOUND_RATE } from "@/lib/health-thresholds"

/** Hücre durumları, lejant sırasıyla. */
export const HEALTH_STATES = ["idle", "ok", "not_found", "errors"] as const
export type HealthState = (typeof HEALTH_STATES)[number]

/** Bir gün / dönem hücresinin durumu: çağrı yok, sorunsuz, çok bulamadım, hata yüksek (önce hata). */
export function healthState(runs: number, errors: number, notFound: number, minRuns = 1): HealthState {
  if (runs === 0) return "idle"
  if (runs >= minRuns && errors / runs > ERROR_RATE.warn) return "errors"
  if (runs >= minRuns && notFound / runs > NOT_FOUND_RATE) return "not_found"
  return "ok"
}

/** Eşik aşan asistanlar (Panel özeti, Analitik dikkat şeridi). */
export const flaggedAssistants = (rows: AssistantHealth[]) =>
  rows.filter((r) => healthState(r.runs, r.errors, r.not_found, MIN_SAMPLE.calls) !== "ok")

/** Memnuniyet oranı (0–1) ya da veri yoksa null. */
export function satisfactionRate(rows: { liked: number; disliked: number }[]): number | null {
  const up = rows.reduce((n, r) => n + r.liked, 0)
  const down = rows.reduce((n, r) => n + r.disliked, 0)
  return up + down ? up / (up + down) : null
}
