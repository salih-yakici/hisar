/** Bağlantılar ve MCP kataloğu: Araçlar sayfası ve asistan formu aynı uç, aynı anahtar ve aynı önbellek. */
import { queryOptions } from "@tanstack/react-query"

import { api } from "@/lib/api-client"
import { POLL, STALE } from "@/lib/query-timing"
import type { McpCard, McpConnection } from "./types"

export const mcpConnectionKeys = {
  connections: ["mcp", "connections"] as const,
  catalog: ["mcp", "catalog"] as const,
}

/** LiteLLM sunucusu kurulurken (202, `provisioning`) liste yoklanır (DZ3 A3). */
export const mcpConnectionsQueryOptions = queryOptions({
  queryKey: mcpConnectionKeys.connections,
  queryFn: ({ signal }) => api.get<McpConnection[]>("/mcp/connections", { signal }),
  refetchInterval: (query) =>
    query.state.data?.some((c) => c.provision_status === "provisioning") ? POLL.active : false,
  refetchIntervalInBackground: false,
})

export const mcpCatalogQueryOptions = queryOptions({
  queryKey: mcpConnectionKeys.catalog,
  queryFn: ({ signal }) => api.get<McpCard[]>("/mcp/catalog", { signal }),
  staleTime: STALE.catalog,
})
