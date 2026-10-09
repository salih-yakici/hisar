import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

import {
  catalogQueryOptions,
  connect,
  connectionsQueryOptions,
  deleteConnection,
  mcpKeys,
  saveContext,
  saveTools,
  toolsQueryOptions,
} from "../api"

export const useMcpCatalog = () => useQuery(catalogQueryOptions)
export const useMcpConnections = () => useQuery(connectionsQueryOptions)
export const useMcpTools = (id: string) => useQuery(toolsQueryOptions(id))

function useInvalidating<TVars, TData>(fn: (vars: TVars) => Promise<TData>) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: fn,
    onSettled: () => queryClient.invalidateQueries({ queryKey: mcpKeys.connections }),
  })
}

export const useConnect = () => useInvalidating(connect)
export const useSaveTools = () => useInvalidating(saveTools)
export const useSaveContext = () => useInvalidating(saveContext)
export const useDeleteConnection = () => useInvalidating(deleteConnection)
