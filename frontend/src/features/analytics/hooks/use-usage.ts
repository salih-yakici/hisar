import { useQuery } from "@tanstack/react-query"

import { usageQueryOptions } from "../api"
import { rangeFor, type RangeKey } from "../range"

export function useUsage(range: RangeKey, enabled = true) {
  const { start, end } = rangeFor(range)
  return useQuery({ ...usageQueryOptions(start, end), enabled })
}
