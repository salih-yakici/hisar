import { queryOptions } from "@tanstack/react-query"

import { api } from "@/lib/api-client"
import type { McpCard, McpConnectInput, McpConnection, McpTools } from "./types"

export const mcpKeys = {
  catalog: ["mcp", "catalog"] as const,
  connections: ["mcp", "connections"] as const, // asistan formu da aynı anahtarı kullanır
  tools: (id: string) => ["mcp", "connections", id, "tools"] as const,
}

export const catalogQueryOptions = queryOptions({
  queryKey: mcpKeys.catalog,
  queryFn: ({ signal }) => api.get<McpCard[]>("/mcp/catalog", { signal }),
  staleTime: 5 * 60_000,
})

export const connectionsQueryOptions = queryOptions({
  queryKey: mcpKeys.connections,
  queryFn: ({ signal }) => api.get<McpConnection[]>("/mcp/connections", { signal }),
})

export const toolsQueryOptions = (id: string) =>
  queryOptions({
    queryKey: mcpKeys.tools(id),
    queryFn: ({ signal }) => api.get<McpTools>(`/mcp/connections/${encodeURIComponent(id)}/tools`, { signal }),
  })

export const connect = (body: McpConnectInput) => api.post<McpConnection>("/mcp/connections", body)

export const saveTools = ({ id, tools, write_tools }: { id: string; tools: string[]; write_tools?: string[] }) =>
  api.put<McpConnection>(`/mcp/connections/${encodeURIComponent(id)}/tools`, { tools, write_tools })

export const saveContext = ({ id, context }: { id: string; context: string | null }) =>
  api.patch<McpConnection>(`/mcp/connections/${encodeURIComponent(id)}`, { context })

export const saveCredentials = ({
  id,
  auth,
  secret,
}: {
  id: string
  auth?: "none" | "bearer" | "api_key" | "basic"
  secret: string | null
}) => api.put<McpConnection>(`/mcp/connections/${encodeURIComponent(id)}/credentials`, { auth, secret })

export const deleteConnection = (id: string) => api.delete<void>(`/mcp/connections/${encodeURIComponent(id)}`)
