import { queryOptions } from "@tanstack/react-query"

import { api } from "@/lib/api-client"
import type {
  AffectedAssistant,
  AssistantSummary,
  McpCard,
  McpConnectInput,
  McpConnection,
  McpTools,
  ToolRule,
  ToolRuleInput,
  ToolRuleTestInput,
  ToolRuleTestResult,
} from "./types"

export const mcpKeys = {
  catalog: ["mcp", "catalog"] as const,
  connections: ["mcp", "connections"] as const, // asistan formu da aynı anahtarı kullanır
  tools: (id: string) => ["mcp", "connections", id, "tools"] as const,
  rules: ["mcp", "rules"] as const,
  impact: (connection: string) => ["assistants", "dependency-impact", connection] as const,
  assistants: ["assistants"] as const,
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

// --- kurum araç kuralları (ADR-049) ---
export const rulesQueryOptions = queryOptions({
  queryKey: mcpKeys.rules,
  queryFn: ({ signal }) => api.get<ToolRule[]>("/mcp/rules", { signal }),
})

/** Kural kapsamı için asistan listesi (asistan özelliğiyle aynı anahtar). */
export const assistantsQueryOptions = queryOptions({
  queryKey: mcpKeys.assistants,
  queryFn: ({ signal }) => api.get<AssistantSummary[]>("/assistants", { signal }),
})

/** Silme / araç kapatma öncesi: bu bağlantıyı kullanan asistanlar. */
export const impactQueryOptions = (connection: string) =>
  queryOptions({
    queryKey: mcpKeys.impact(connection),
    queryFn: ({ signal }) =>
      api.get<AffectedAssistant[]>(`/assistants/dependency-impact?connection=${encodeURIComponent(connection)}`, {
        signal,
      }),
  })

export const createRule = (body: ToolRuleInput) => api.post<ToolRule>("/mcp/rules", body)
export const updateRule = ({ id, body }: { id: string; body: ToolRuleInput }) =>
  api.put<ToolRule>(`/mcp/rules/${encodeURIComponent(id)}`, body)
export const deleteRule = (id: string) => api.delete<void>(`/mcp/rules/${encodeURIComponent(id)}`)
export const reorderRules = (ids: string[]) => api.put<ToolRule[]>("/mcp/rules/order", { ids })
export const testRules = (body: ToolRuleTestInput) => api.post<ToolRuleTestResult>("/mcp/rules/test", body)

export const deleteConnection = (id: string) => api.delete<void>(`/mcp/connections/${encodeURIComponent(id)}`)
