import { toCsv } from "@/lib/csv"
import type { Usage } from "./types"

/** Günlük kullanım CSV'si (biçim lib/csv). */
export function usageCsv(u: Usage): string {
  const models = [...new Set(u.daily.flatMap((d) => Object.keys(d.by_model)))].sort()
  const head = [
    "tarih",
    "istek",
    "hatali",
    "girdi_token",
    "cikti_token",
    "harcama",
    ...models.map((m) => `istek_${m || "diger"}`),
  ]
  const rows = u.daily.map((d) => [
    d.day,
    d.metrics.requests,
    d.metrics.failed,
    d.metrics.prompt_tokens,
    d.metrics.completion_tokens,
    d.metrics.spend.toFixed(4).replace(".", ","),
    ...models.map((m) => d.by_model[m] ?? 0),
  ])
  return toCsv(head, rows)
}
