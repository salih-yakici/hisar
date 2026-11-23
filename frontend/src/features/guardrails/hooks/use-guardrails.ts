import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

import { guardrailKeys, guardrailsQueryOptions, previewGuardrails, saveGuardrails } from "../api"

export const useGuardrails = () => useQuery(guardrailsQueryOptions)

export function useUpdateGuardrails() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: saveGuardrails,
    onSuccess: (data) => queryClient.setQueryData(guardrailKeys.all, data),
  })
}

export const usePreviewGuardrails = () => useMutation({ mutationFn: previewGuardrails })
