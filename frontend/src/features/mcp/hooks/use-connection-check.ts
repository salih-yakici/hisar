/** "Şimdi denetle" (ARC): sistem gerçekten denenir; yazan uç ve araç çağrılmaz, sınır sunucuda. */
import { useMutation, useQueryClient } from "@tanstack/react-query"

import { mcpKeys } from "@/features/mcp/api"
import { api } from "@/lib/api-client"
import type { components } from "@/lib/api-types.gen"

export type ConnectionCheck = components["schemas"]["ConnectionCheckOut"]

const checkConnection = (id: string) =>
  api.post<ConnectionCheck>(`/mcp/connections/${encodeURIComponent(id)}/check`, {})

function useChecking<TVars, TData>(fn: (vars: TVars) => Promise<TData>) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: fn,
    onSettled: () => queryClient.invalidateQueries({ queryKey: mcpKeys.connections }),
  })
}

export const useCheckConnection = () => useChecking(checkConnection)

/** Listedekilerin hepsi; birinin hatası ötekileri durdurmaz, denetlenemeyenlerin hataları döner. */
export const useCheckConnections = () =>
  useChecking(async (ids: string[]) =>
    (await Promise.allSettled(ids.map(checkConnection))).flatMap((r): unknown[] =>
      r.status === "rejected" ? [r.reason] : []
    )
  )
