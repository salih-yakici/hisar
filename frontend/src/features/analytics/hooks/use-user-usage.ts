import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

import {
  endUsersQueryOptions,
  resetUsageLimit,
  saveUsageLimit,
  usageLimitsQueryOptions,
  usersUsageQueryOptions,
} from "../api"
import { rangeFor, type RangeKey } from "../range"
import { usageKeys } from "../api"

export function useUsersUsage(range: RangeKey) {
  const { start, end } = rangeFor(range)
  return useQuery(usersUsageQueryOptions(start, end))
}

export function useEndUsers(range: RangeKey, enabled: boolean) {
  const { start, end } = rangeFor(range)
  return useQuery({ ...endUsersQueryOptions(start, end), enabled })
}

export const useUsageLimits = () => useQuery(usageLimitsQueryOptions)

/** Bütçe değişince kişi listesi (sınır çubuğu) ve kişinin kendi uyarısı da tazelenir. */
function useLimitMutation<TVars>(fn: (vars: TVars) => Promise<void>) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: fn,
    onSettled: () => queryClient.invalidateQueries({ queryKey: usageKeys.all }),
  })
}

export const useUpdateUsageLimit = () => useLimitMutation(saveUsageLimit)
export const useResetUsageLimit = () => useLimitMutation(resetUsageLimit)
