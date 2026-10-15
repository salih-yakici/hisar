import type { AssistantHealth } from "./types"

/** Eşikler (operatör konsoluyla aynı varsayılanlar, docs/03 › asistan sağlığı): az koşuda oran gürültüdür. */
export const HEALTH_MIN_RUNS = 20
export const HEALTH_ERROR_RATE = 0.05
export const HEALTH_NOT_FOUND_RATE = 0.4

export type HealthState = "idle" | "ok" | "not_found" | "errors"

/** Bir gün / dönem hücresinin durumu: çağrı yok, sorunsuz, çok bulamadım, hata yüksek (önce hata). */
export function healthState(runs: number, errors: number, notFound: number, minRuns = 1): HealthState {
  if (runs === 0) return "idle"
  if (runs >= minRuns && errors / runs > HEALTH_ERROR_RATE) return "errors"
  if (runs >= minRuns && notFound / runs > HEALTH_NOT_FOUND_RATE) return "not_found"
  return "ok"
}

/** Eşik aşan asistanlar (Panel özeti, Analitik dikkat şeridi). */
export const flaggedAssistants = (rows: AssistantHealth[]) =>
  rows.filter((r) => healthState(r.runs, r.errors, r.not_found, HEALTH_MIN_RUNS) !== "ok")

/** Memnuniyet oranı (0–1) ya da veri yoksa null. */
export function satisfactionRate(rows: { liked: number; disliked: number }[]): number | null {
  const up = rows.reduce((n, r) => n + r.liked, 0)
  const down = rows.reduce((n, r) => n + r.disliked, 0)
  return up + down ? up / (up + down) : null
}
