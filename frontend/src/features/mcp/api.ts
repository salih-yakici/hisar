import { queryOptions } from "@tanstack/react-query"

import { api } from "@/lib/api-client"
import type {
  AffectedAssistant,
  ApiConnectInput,
  ApiDetail,
  ApiPreview,
  ApiSourceInput,
  ApiTryResult,
  AssistantSummary,
  McpCard,
  McpConnectInput,
  McpConnection,
  McpMyLink,
  McpTools,
  ToolRule,
  ToolRuleInput,
  ToolRuleTestInput,
  ToolRuleTestResult,
} from "./types"
import { POLL, STALE } from "@/lib/query-timing"
import { hasPerm } from "@/lib/permissions"
import type { components } from "@/lib/api-types.gen"

export const mcpKeys = {
  catalog: ["mcp", "catalog"] as const,
  connections: ["mcp", "connections"] as const, // asistan formu da aynı anahtarı kullanır
  tools: (id: string) => ["mcp", "connections", id, "tools"] as const,
  rules: ["mcp", "rules"] as const,
  impact: (connection: string) => ["assistants", "dependency-impact", connection] as const,
  assistants: ["assistants"] as const,
  api: (id: string) => ["mcp", "connections", id, "api"] as const,
  myLinks: ["mcp", "my-links"] as const,
}

// --- kullanıcının kendi hesapları (ADR-072) ---
export const myLinksQueryOptions = queryOptions({
  queryKey: mcpKeys.myLinks,
  queryFn: ({ signal }) => api.get<McpMyLink[]>("/mcp/my-links", { signal }),
})
export const unlinkAccount = (id: string) => api.delete<void>(`/mcp/connections/${encodeURIComponent(id)}/oauth`)
export const revokeAllLinks = (id: string) =>
  api.post<components["schemas"]["McpRevokedOut"]>(`/mcp/connections/${encodeURIComponent(id)}/oauth/revoke-all`, {})

// --- REST API bağlantısı (ADR-051) ---
export const previewApi = (body: ApiSourceInput) => api.post<ApiPreview>("/mcp/api/preview", body)
/** Aynı formun tekrarı (çift tıklama, ağ hatası sonrası yeniden gönderme) ikinci bağlantı açmaz (DZ3 A3). */
const idempotent = (key: string) => ({ headers: { "Idempotency-Key": key } })
export const connectApi = ({ idempotencyKey, ...body }: ApiConnectInput & { idempotencyKey: string }) =>
  api.post<McpConnection>("/mcp/api/connections", body, idempotent(idempotencyKey))
export const apiDetailQueryOptions = (id: string) =>
  queryOptions({
    queryKey: mcpKeys.api(id),
    queryFn: ({ signal }) => api.get<ApiDetail>(`/mcp/api/connections/${encodeURIComponent(id)}`, { signal }),
  })
export const saveApiCredentials = ({
  id,
  ...body
}: {
  id: string
  auth: ApiConnectInput["auth"]
  auth_name: string | null
  secret: string | null
}) => api.put<McpConnection>(`/mcp/api/connections/${encodeURIComponent(id)}/credentials`, body)
export const tryApi = ({ id, name, args }: { id: string; name: string; args: Record<string, unknown> }) =>
  api.post<ApiTryResult>(`/mcp/api/connections/${encodeURIComponent(id)}/try`, { name, arguments: args })

export const catalogQueryOptions = queryOptions({
  queryKey: mcpKeys.catalog,
  queryFn: ({ signal }) => api.get<McpCard[]>("/mcp/catalog", { signal }),
  staleTime: STALE.catalog,
})

/** LiteLLM sunucusu kurulurken (202, `provisioning`) liste bu aralıkla yoklanır (DZ3 A3). */

export const connectionsQueryOptions = queryOptions({
  queryKey: mcpKeys.connections,
  queryFn: ({ signal }) => api.get<McpConnection[]>("/mcp/connections", { signal }),
  refetchInterval: (query) =>
    query.state.data?.some((c) => c.provision_status === "provisioning") ? POLL.active : false,
  refetchIntervalInBackground: false,
})

export const toolsQueryOptions = (id: string) =>
  queryOptions({
    queryKey: mcpKeys.tools(id),
    queryFn: ({ signal }) => api.get<McpTools>(`/mcp/connections/${encodeURIComponent(id)}/tools`, { signal }),
  })

export const connect = ({ idempotencyKey, ...body }: McpConnectInput & { idempotencyKey: string }) =>
  api.post<McpConnection>("/mcp/connections", body, idempotent(idempotencyKey))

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

/** "İkinci kişi onaylar" (KK-B) onaylayıcıları: onay isteklerini inceleme izni olanlar (rol adı değil, YT). */
export const approversQueryOptions = queryOptions({
  queryKey: ["users", "approvers"] as const,
  queryFn: async ({ signal }) =>
    (await api.get<components["schemas"]["UserOut"][]>("/users", { signal })).filter((u) =>
      hasPerm(u.permissions, "platform.approvals.review")
    ),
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

/** Kullananlar (YT3 K9): boş = herkes; grubu dışındaki kişinin koşusunda bu bağlantının araçları ajana verilmez. */
export const setConnectionAccess = ({ id, groups }: { id: string; groups: string[] }) =>
  api.put<McpConnection>(`/mcp/connections/${encodeURIComponent(id)}/access`, { allowed_groups: groups })
