import { useQuery } from "@tanstack/react-query"

import { patternsQueryOptions, usageQueryOptions } from "../api"
import { rangeFor, type RangeKey } from "../range"

export function usePatterns(range: RangeKey, assistant?: string) {
  const { start, end } = rangeFor(range)
  return useQuery(patternsQueryOptions(start, end, assistant))
}

/** Bu takvim ayının kullanımı (bütçe gidişatı): ayın 1'inden bugüne. */
export function useMonthUsage(today: Date = new Date()) {
  const iso = (d: Date) =>
    `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`
  return useQuery(usageQueryOptions(iso(new Date(today.getFullYear(), today.getMonth(), 1)), iso(today)))
}
