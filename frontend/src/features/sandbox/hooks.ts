import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

import {
  addSandboxDomain,
  addSandboxDomains,
  deleteSandboxDomain,
  sandboxDomainKeys,
  sandboxDomainsQueryOptions,
} from "./api"

export const useSandboxDomains = (enabled = true) => useQuery({ ...sandboxDomainsQueryOptions, enabled })

function useDomainMutation<TVars, TData>(fn: (vars: TVars) => Promise<TData>) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: fn,
    onSettled: () => queryClient.invalidateQueries({ queryKey: sandboxDomainKeys.all }),
  })
}

export const useAddSandboxDomain = () => useDomainMutation(addSandboxDomain)
export const useAddSandboxDomains = () => useDomainMutation(addSandboxDomains)
export const useDeleteSandboxDomain = () => useDomainMutation(deleteSandboxDomain)
