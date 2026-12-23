import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

import { STALE } from "@/lib/query-timing"
import { projectKeys, saveShares, shareCandidatesQueryOptions, sharesQueryOptions } from "../api"

/** Paylaşım listesi pencere her açılışta sunucudan okunur (önbellekte kalmaz): eski sürümle düzenlenmez. */
export function useProjectShares(projectId: string) {
  return useQuery({ ...sharesQueryOptions(projectId), gcTime: 0 })
}

export function useLoadShares(projectId: string) {
  const queryClient = useQueryClient()
  return () => queryClient.fetchQuery({ ...sharesQueryOptions(projectId), staleTime: 0 })
}

/** Kartlardaki ve proje sayfasındaki "kimler görüyor" da değişir: projeler birlikte tazelenir. */
export function useSaveShares(projectId: string) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: saveShares(projectId),
    onSettled: () => queryClient.invalidateQueries({ queryKey: projectKeys.all }),
  })
}

/** Arama; dakikalık sınırı olduğu için hata kendiliğinden yinelenmez. */
export function useShareCandidates(query: string, enabled: boolean) {
  return useQuery({
    ...shareCandidatesQueryOptions(query),
    enabled,
    retry: false,
    staleTime: STALE.short,
    gcTime: STALE.short,
  })
}
