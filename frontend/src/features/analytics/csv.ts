import type { Usage } from "./types"

/** Günlük kullanım CSV'si (Excel Türkçe yerelinde açılsın diye ; ayraç ve UTF-8 BOM). */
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
  return "﻿" + [head, ...rows].map((r) => r.join(";")).join("\r\n") + "\r\n"
}
