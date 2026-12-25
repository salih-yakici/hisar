import { queryOptions } from "@tanstack/react-query"

import { isOpenTool } from "@/features/mcp/connection-status"
import { api } from "@/lib/api-client"
import { ApiError } from "@/lib/api-error"
import type {
  AffectedAssistant,
  ApiConnectInput,
  ApiDetail,
  ApiKind,
  ApiOperationInput,
  ApiOperationRemoved,
  ApiOperationSaved,
  ApiPreview,
  ApiSourceInput,
  ApiTryResult,
  McpConnectInput,
  McpConnection,
  McpCredentialsInput,
  McpMyLink,
  McpTools,
  ToolRule,
  ToolRuleInput,
  ToolRuleTestInput,
  ToolRuleTestResult,
} from "./types"
import type { components } from "@/lib/api-types.gen"
import { hasPerm } from "@/lib/permissions"
import { type User, usersKeys } from "@/lib/users/api"
import { mcpConnectionKeys } from "@/lib/mcp-connections/api"

export const mcpKeys = {
  catalog: mcpConnectionKeys.catalog,
  connections: mcpConnectionKeys.connections, // asistan formu da aynı anahtarı kullanır
  tools: (id: string) => ["mcp", "connections", id, "tools"] as const,
  rules: ["mcp", "rules"] as const,
  impact: (connection: string) => ["assistants", "dependency-impact", connection] as const,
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
const operationsUrl = (id: string, name?: string) =>
  `/mcp/api/connections/${encodeURIComponent(id)}/operations${name ? `/${encodeURIComponent(name)}` : ""}`
/** Uç ekle (`name` yok) ya da düzenle: ucun tamamı gider. Anlamı değişen uca sunucu yeni ad verir (`renamed_from`).
 * `idempotencyKey` yalnız eklemede gider: tekrarlanan istek ikinci uç açmaz. */
export const saveOperation = ({
  id,
  name,
  body,
  idempotencyKey,
}: {
  id: string
  name?: string
  body: ApiOperationInput
  idempotencyKey: string
}) =>
  name
    ? api.put<ApiOperationSaved>(operationsUrl(id, name), body)
    : api.post<ApiOperationSaved>(operationsUrl(id), body, idempotent(idempotencyKey))
export const deleteOperation = ({ id, name }: { id: string; name: string }) =>
  api.delete<ApiOperationRemoved>(operationsUrl(id, name))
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

export const toolsQueryOptions = (id: string) =>
  queryOptions({
    queryKey: mcpKeys.tools(id),
    queryFn: ({ signal }) => api.get<McpTools>(`/mcp/connections/${encodeURIComponent(id)}/tools`, { signal }),
  })

export const connect = ({ idempotencyKey, ...body }: McpConnectInput & { idempotencyKey: string }) =>
  api.post<McpConnection>("/mcp/connections", body, idempotent(idempotencyKey))

export const saveTools = ({ id, tools, write_tools }: { id: string; tools: string[]; write_tools?: string[] }) =>
  api.put<McpConnection>(`/mcp/connections/${encodeURIComponent(id)}/tools`, { tools, write_tools })

/** Tek aracı açar ya da kapatır; öteki araçlar sunucudaki güncel hâliyle kalır (önbellek değil, yeni istek: arada başka
 * yöneticinin kapattığı araç geri açılmaz). `replaces`: aracın önceki adı. Zaten istenen durumdaysa yazmaz (`null`). */
export async function setToolOpen({
  id,
  name,
  replaces,
  kind,
  open,
}: {
  id: string
  name: string
  replaces?: string
  kind: Exclude<ApiKind, "destructive">
  open: boolean
}): Promise<McpConnection | null> {
  const now = (await api.get<McpConnection[]>("/mcp/connections")).find((c) => c.id === id)
  if (!now) throw new ApiError(404, "not_found", null)
  if (isOpenTool(now, name) === open) return null
  const list = (names: readonly string[], own: boolean) => [
    ...names.filter((n) => n !== name && n !== replaces),
    ...(own && open ? [name] : []),
  ]
  return saveTools({
    id,
    tools: list(now.enabled_tools, kind === "read"),
    write_tools: list(now.write_tools ?? [], kind === "write"),
  })
}

export const saveContext = ({ id, context }: { id: string; context: string | null }) =>
  api.patch<McpConnection>(`/mcp/connections/${encodeURIComponent(id)}`, { context })

export const saveCredentials = ({
  id,
  auth,
  secret,
}: {
  id: string
  auth?: McpCredentialsInput["auth"]
  secret: string | null
}) => api.put<McpConnection>(`/mcp/connections/${encodeURIComponent(id)}/credentials`, { auth, secret })

// --- kurum araç kuralları (ADR-049) ---
export const rulesQueryOptions = queryOptions({
  queryKey: mcpKeys.rules,
  queryFn: ({ signal }) => api.get<ToolRule[]>("/mcp/rules", { signal }),
})

/** "İkinci kişi onaylar" (KK-B) onaylayıcıları: onay isteklerini inceleme izni olanlar (rol adı değil, YT). */
export const approversQueryOptions = queryOptions({
  queryKey: usersKeys.approvers,
  queryFn: async ({ signal }) =>
    (await api.get<User[]>("/users", { signal })).filter((u) => hasPerm(u.permissions, "platform.approvals.review")),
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
