import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

import { saveValueMinutes, valueQueryOptions } from "../api"
import { rangeFor, type RangeKey } from "../range"
import { usageKeys } from "../api"

export function useValue(range: RangeKey) {
  const { start, end } = rangeFor(range)
  return useQuery(valueQueryOptions(start, end))
}

export function useUpdateValueMinutes() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: saveValueMinutes,
    onSettled: () => queryClient.invalidateQueries({ queryKey: usageKeys.valueAll }),
  })
}
