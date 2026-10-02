import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

import { apiKeyKeys, apiKeysQueryOptions, createApiKey, deleteApiKey } from "../api"

export function useApiKeys() {
  return useQuery(apiKeysQueryOptions)
}

export function useCreateApiKey() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: createApiKey,
    onSettled: () => queryClient.invalidateQueries({ queryKey: apiKeyKeys.all }),
  })
}

export function useDeleteApiKey() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: deleteApiKey,
    onSettled: () => queryClient.invalidateQueries({ queryKey: apiKeyKeys.all }),
  })
}
