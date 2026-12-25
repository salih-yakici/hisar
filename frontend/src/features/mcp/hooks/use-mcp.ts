import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

import {
  connect,
  apiDetailQueryOptions,
  approversQueryOptions,
  connectApi,
  previewApi,
  saveApiCredentials,
  tryApi,
  createRule,
  deleteConnection,
  deleteOperation,
  deleteRule,
  impactQueryOptions,
  mcpKeys,
  myLinksQueryOptions,
  reorderRules,
  revokeAllLinks,
  setConnectionAccess,
  unlinkAccount,
  rulesQueryOptions,
  testRules,
  updateRule,
  saveContext,
  saveCredentials,
  saveOperation,
  saveTools,
  toolsQueryOptions,
} from "../api"
import { assistantsQueryOptions } from "@/lib/assistants/api"
import { mcpCatalogQueryOptions, mcpConnectionsQueryOptions } from "@/lib/mcp-connections/api"

export const useMcpCatalog = () => useQuery(mcpCatalogQueryOptions)
export const useMcpConnections = () => useQuery(mcpConnectionsQueryOptions)
export const useMcpTools = (id: string) => useQuery({ ...toolsQueryOptions(id), enabled: !!id })

function useInvalidating<TVars, TData>(fn: (vars: TVars) => Promise<TData>) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: fn,
    onSettled: () => queryClient.invalidateQueries({ queryKey: mcpKeys.connections }),
  })
}

export const useConnect = () => useInvalidating(connect)
// Kullanıcının kendi hesapları (ADR-072)
export const useMyLinks = () => useQuery(myLinksQueryOptions)
export function useUnlinkAccount() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: unlinkAccount,
    onSettled: () => queryClient.invalidateQueries({ queryKey: mcpKeys.myLinks }),
  })
}
export const useRevokeAllLinks = () => useInvalidating(revokeAllLinks)
export const useUpdateConnectionAccess = () => useInvalidating(setConnectionAccess)
// REST API bağlantısı (ADR-051)
export const usePreviewApi = () => useMutation({ mutationFn: previewApi })
export const useConnectApi = () => useInvalidating(connectApi)
export const useApiDetail = (id: string, enabled = true) => useQuery({ ...apiDetailQueryOptions(id), enabled })
export const useUpdateApiCredentials = () => useMutation({ mutationFn: saveApiCredentials })
export const useTryApi = () => useMutation({ mutationFn: tryApi })
export const useUpdateTools = () => useInvalidating(saveTools)
export const useUpdateContext = () => useInvalidating(saveContext)
export function useUpdateCredentials() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: saveCredentials,
    // araç listesi yeni kimlikle yeniden okunur
    onSettled: (_d, _e, vars) => queryClient.invalidateQueries({ queryKey: mcpKeys.tools(vars.id) }),
  })
}
/** Bağlantı ya da uç değişince kuralları da değişebilir: silinir, kapanır ya da yeni ada taşınır. */
function useInvalidatingRules<TVars, TData>(fn: (vars: TVars) => Promise<TData>) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: fn,
    onSettled: () =>
      Promise.all([
        queryClient.invalidateQueries({ queryKey: mcpKeys.connections }),
        queryClient.invalidateQueries({ queryKey: mcpKeys.rules }),
      ]),
  })
}
export const useDeleteConnection = () => useInvalidatingRules(deleteConnection)
// REST bağlantısının uçları (ARC)
export const useSaveOperation = () => useInvalidatingRules(saveOperation)
export const useDeleteOperation = () => useInvalidatingRules(deleteOperation)

// --- kurum araç kuralları (ADR-049) ---
export const useToolRules = () => useQuery(rulesQueryOptions)
export const useRuleAssistants = () => useQuery(assistantsQueryOptions)
export const useRuleApprovers = (enabled: boolean) => useQuery({ ...approversQueryOptions, enabled })
export const useConnectionImpact = (connection: string, enabled: boolean) =>
  useQuery({ ...impactQueryOptions(connection), enabled })

function useRuleMutation<TVars, TData>(fn: (vars: TVars) => Promise<TData>) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: fn,
    onSettled: () => queryClient.invalidateQueries({ queryKey: mcpKeys.rules }),
  })
}

export const useCreateRule = () => useRuleMutation(createRule)
export const useUpdateRule = () => useRuleMutation(updateRule)
export const useDeleteRule = () => useRuleMutation(deleteRule)
export const useReorderRules = () => useRuleMutation(reorderRules)
export const useTestRules = () => useMutation({ mutationFn: testRules })
