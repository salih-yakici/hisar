import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

import { questionInsightsQueryOptions, setQuestionInsights, tenantQueryOptions } from "../api"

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
