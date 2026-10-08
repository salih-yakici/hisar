import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

import {
  questionInsightsQueryOptions,
  saveSso,
  setQuestionInsights,
  setSsoEnabled,
  setSsoGroups,
  ssoQueryOptions,
  submitSso,
  tenantQueryOptions,
  verifySsoDomain,
  withdrawSso,
} from "../api"
import type { Sso } from "../types"

export function useTenant() {
  return useQuery(tenantQueryOptions)
}

export function useQuestionInsights(enabled = true) {
  return useQuery({ ...questionInsightsQueryOptions, enabled })
}

/** Açıp kapatınca kurum bilgisi (sohbet notu) ve asistan detayları da tazelenir. */
export function useSetQuestionInsights() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: setQuestionInsights,
    onSettled: () => {
      void queryClient.invalidateQueries({ queryKey: ["tenant"] })
      void queryClient.invalidateQueries({ queryKey: ["assistants"] })
    },
  })
}

export function useSso(enabled = true) {
  return useQuery({ ...ssoQueryOptions, enabled })
}

/** SSO işlemleri yanıtta güncel durumu döner: önbelleğe doğrudan yazılır (geri çekmede yeniden okunur). */
function useSsoMutation<TVars>(fn: (vars: TVars) => Promise<Sso | void>) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: fn,
    onSuccess: (data) => {
      if (data) queryClient.setQueryData(ssoQueryOptions.queryKey, data)
      else void queryClient.invalidateQueries({ queryKey: ssoQueryOptions.queryKey })
    },
  })
}

export const useSaveSso = () => useSsoMutation(saveSso)
export const useVerifySsoDomain = () => useSsoMutation(verifySsoDomain)
export const useSubmitSso = () => useSsoMutation(submitSso)
export const useSetSsoGroups = () => useSsoMutation(setSsoGroups)
export const useSetSsoEnabled = () => useSsoMutation(setSsoEnabled)
export const useWithdrawSso = () => useSsoMutation(withdrawSso)
