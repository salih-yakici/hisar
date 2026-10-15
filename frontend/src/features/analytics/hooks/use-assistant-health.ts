import { useQuery } from "@tanstack/react-query"

import { assistantHealthQueryOptions } from "../api"
import { rangeFor, type RangeKey } from "../range"

export function useAssistantHealth(range: RangeKey, enabled = true) {
  const { start, end } = rangeFor(range)
  return useQuery({ ...assistantHealthQueryOptions(start, end), enabled })
}
