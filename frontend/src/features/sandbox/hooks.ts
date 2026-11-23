import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

import {
  addSandboxDomain,
  addSandboxDomains,
  deleteSandboxDomain,
  sandboxDomainKeys,
  sandboxDomainsQueryOptions,
  sandboxInternetQueryOptions,
  setSandboxInternet,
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

export const useSandboxInternet = (enabled = true) => useQuery({ ...sandboxInternetQueryOptions, enabled })

export function useUpdateSandboxInternet() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: setSandboxInternet,
    onSuccess: (data) => queryClient.setQueryData(sandboxDomainKeys.mode, data),
  })
}

/** Kod çalıştırma ve tarayıcı için ağ kapalı mı (IE): izin listesi kipinde izin listesi boş. Bilinmiyorsa (yönetici
 * değil, yükleniyor) false: uyarı gösterilmez. */
export function useNetworkClosed(enabled: boolean) {
  const mode = useSandboxInternet(enabled)
  const domains = useSandboxDomains(enabled)
  return (
    mode.isSuccess &&
    domains.isSuccess &&
    mode.data.mode === "allowlist" &&
    !domains.data.some((d) => d.kind === "allow")
  )
}
