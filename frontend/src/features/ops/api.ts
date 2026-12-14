import { queryOptions } from "@tanstack/react-query"

import { api } from "@/lib/api-client"
import type {
  OpsCapacity,
  OpsCentralLexicon,
  OpsCentralLexiconInput,
  OpsWaitPhrase,
  OpsGuardModel,
  OpsAssistantHealthList,
  OpsLimits,
  OpsMcp,
  OpsMe,
  OpsModelPrice,
  OpsPriceChange,
  OpsPrices,
  OpsSsoDetail,
  OpsSsoRow,
  OpsTenant,
  OpsTemplateDetail,
  OpsTemplateRow,
  OpsTenantDetail,
  OpsTool,
  TemplateAudience,
  TenantStatus,
} from "./types"
import { POLL, STALE } from "@/lib/query-timing"
import type { components as opsComponents } from "@/lib/ops-api-types.gen"
import type { AssistantHealthReport } from "@/components/shared/assistant-health-panel"

/** ops-api (ADR-029): ops ana makinesinde /api → ops-api; aynı istemci, CSRF başlığı aynı. */
export const opsKeys = {
  me: ["ops", "me"] as const,
  applications: ["ops", "applications"] as const,
  tenants: (status?: TenantStatus) => ["ops", "tenants", status ?? "all"] as const,
  tenant: (slug: string) => ["ops", "tenant", slug] as const,
  mcp: ["ops", "mcp"] as const,
  tools: ["ops", "tools"] as const,
  prices: ["ops", "prices"] as const,
  models: ["ops", "models"] as const,
  guardModel: ["ops", "guard", "model"] as const,
  health: (days: number) => ["ops", "assistant-health", days] as const,
  tenantHealth: (slug: string, days: number) => ["ops", "tenant", slug, "assistant-health", days] as const,
  tenantLimits: (slug: string) => ["ops", "tenant", slug, "limits"] as const,
  priceHistory: (model: string) => ["ops", "prices", model, "history"] as const,
  sso: ["ops", "sso"] as const,
  tenantSso: (slug: string) => ["ops", "tenant", slug, "sso"] as const,
  templates: ["ops", "templates"] as const,
  template: (slug: string) => ["ops", "templates", slug] as const,
  centralLexicon: ["ops", "voice", "lexicon"] as const,
  waitPhrases: ["ops", "wait-phrases"] as const,
  all: ["ops"] as const,
  capacity: ["ops", "capacity"] as const,
}

export const opsMeQueryOptions = queryOptions({
  queryKey: opsKeys.me,
  queryFn: ({ signal }) => api.get<OpsMe>("/ops/me", { signal }),
  retry: false,
  staleTime: STALE.short,
})

export const applicationsQueryOptions = queryOptions({
  queryKey: opsKeys.applications,
  queryFn: ({ signal }) => api.get<OpsTenant[]>("/ops/applications", { signal }),
})

export const tenantsQueryOptions = (status?: TenantStatus) =>
  queryOptions({
    queryKey: opsKeys.tenants(status),
    queryFn: ({ signal }) => api.get<OpsTenant[]>(`/ops/tenants${status ? `?status=${status}` : ""}`, { signal }),
  })

export const tenantQueryOptions = (slug: string) =>
  queryOptions({
    queryKey: opsKeys.tenant(slug),
    queryFn: ({ signal }) => api.get<OpsTenantDetail>(`/ops/tenants/${encodeURIComponent(slug)}`, { signal }),
  })

export const mcpQueryOptions = queryOptions({
  queryKey: opsKeys.mcp,
  queryFn: ({ signal }) => api.get<OpsMcp[]>("/ops/mcp", { signal }),
})

const slugPath = (slug: string) => encodeURIComponent(slug)
export const approveApplication = (slug: string) => api.post<OpsTenant>(`/ops/applications/${slugPath(slug)}/approve`)
export const rejectApplication = ({ slug, reason }: { slug: string; reason: string }) =>
  api.post<void>(`/ops/applications/${slugPath(slug)}/reject`, { reason })
export const suspendTenant = ({ slug, reason }: { slug: string; reason: string }) =>
  api.post<opsComponents["schemas"]["OpsSuspendOut"]>(`/ops/tenants/${slugPath(slug)}/suspend`, { reason })
export const reactivateTenant = (slug: string) =>
  api.post<opsComponents["schemas"]["OpsSuspendOut"]>(`/ops/tenants/${slugPath(slug)}/reactivate`)
export const reviewMcp = ({ id, approve, reason }: { id: string; approve: boolean; reason?: string }) =>
  api.post<void>(`/ops/mcp/${encodeURIComponent(id)}/review`, { approve, reason: reason ?? null })
export const opsLogout = () => api.post<opsComponents["schemas"]["LogoutOut"]>("/auth/logout")

/** Şablon kataloğu (SK, ADR-080): platform-operator ya da catalog-editor. */
export const templatesQueryOptions = queryOptions({
  queryKey: opsKeys.templates,
  queryFn: ({ signal }) => api.get<OpsTemplateRow[]>("/ops/templates", { signal }),
})

export const templateQueryOptions = (slug: string) =>
  queryOptions({
    queryKey: opsKeys.template(slug),
    queryFn: ({ signal }) => api.get<OpsTemplateDetail>(`/ops/templates/${slugPath(slug)}`, { signal }),
  })

/** Taslak: YAML (dosya / yapıştırma) ya da form alanlarından katalog sözlüğü — ikisinden biri. */
export const saveTemplateDraft = (body: { yaml: string } | { document: Record<string, unknown> }) =>
  api.post<OpsTemplateDetail>("/ops/templates/draft", body)
export const publishTemplate = ({ slug, ...body }: { slug: string; audience: TemplateAudience; tenants: string[] }) =>
  api.post<OpsTemplateDetail>(`/ops/templates/${slugPath(slug)}/publish`, body)
export const setTemplateAudience = ({
  slug,
  ...body
}: {
  slug: string
  audience: TemplateAudience
  tenants: string[]
}) => api.put<OpsTemplateDetail>(`/ops/templates/${slugPath(slug)}/audience`, body)
export const withdrawTemplate = ({ slug, reason }: { slug: string; reason: string }) =>
  api.post<OpsTemplateDetail>(`/ops/templates/${slugPath(slug)}/withdraw`, { reason })

/** Keycloak'a tam sayfa (hisar-ops realm'i, her seferinde parola + doğrulama kodu). */
export const opsLoginUrl = (next = "/ops") => `/api/auth/login?next=${encodeURIComponent(next)}`
export const setBilling = ({
  slug,
  body,
}: {
  slug: string
  body: { price_factor: number; monthly_budget: number | null }
}) => api.put<OpsTenant>(`/ops/tenants/${slugPath(slug)}/billing`, body)

/** Kokpit: kurumların canlı kapasitesi (ADR-087); 10 sn'de bir yenilenir. */
export const capacityQueryOptions = queryOptions({
  queryKey: opsKeys.capacity,
  queryFn: ({ signal }) => api.get<OpsCapacity[]>("/ops/capacity", { signal }),
  refetchInterval: POLL.slow,
})
export const toolsQueryOptions = queryOptions({
  queryKey: opsKeys.tools,
  queryFn: ({ signal }) => api.get<OpsTool[]>("/ops/tools", { signal }),
  staleTime: STALE.catalog,
})

/** Grafana Explore: bu kurumun son 24 saatlik logları (tenant_id log alanıdır, etiket değil — ADR-016 md. 5). */
export function grafanaTenantLogsUrl(grafana: string, tenantId: string): string {
  const panes = {
    k: {
      datasource: "loki",
      queries: [{ refId: "A", datasource: { type: "loki", uid: "loki" }, expr: `{service=~".+"} |= "${tenantId}"` }],
      range: { from: "now-24h", to: "now" },
    },
  }
  return `${grafana.replace(/\/$/, "")}/explore?schemaVersion=1&orgId=1&panes=${encodeURIComponent(JSON.stringify(panes))}`
}

/** Liste fiyatları (ADR-030 eki): 1M token, platform para birimi; değişiklik geçmişe eklenir, LiteLLM'e hemen yazılır. */
export const pricesQueryOptions = queryOptions({
  queryKey: opsKeys.prices,
  queryFn: ({ signal }) => api.get<OpsPrices>("/ops/prices", { signal }),
})

/** Model kataloğu (ADR-026 eki, salt okunur): açık, beklemede ve emekli modeller; pay toplamı yalnızca açıklardan. */
export const modelsQueryOptions = queryOptions({
  queryKey: opsKeys.models,
  queryFn: ({ signal }) => api.get<opsComponents["schemas"]["OpsModelsOut"]>("/ops/models", { signal }),
})

/** Koruma modeli (KS): platform geneli yargıç modeli seçimi, seçenekler, son değişiklikler, servis ve model sağlığı. */
export const guardModelQueryOptions = queryOptions({
  queryKey: opsKeys.guardModel,
  queryFn: ({ signal }) => api.get<OpsGuardModel>("/ops/guard/model", { signal }),
})

/** `model: null` anlamsal denetimi kapatır (kural katmanı sürer). */
export const setGuardModel = (model: string | null) => api.put<OpsGuardModel>("/ops/guard/model", { model })

export const priceHistoryQueryOptions = (model: string) =>
  queryOptions({
    queryKey: opsKeys.priceHistory(model),
    queryFn: ({ signal }) => api.get<OpsPriceChange[]>(`/ops/prices/${encodeURIComponent(model)}/history`, { signal }),
  })

export const setPrice = ({
  model,
  body,
}: {
  model: string
  body: { price_in: number; price_out: number; reason: string }
}) => api.put<OpsModelPrice>(`/ops/prices/${encodeURIComponent(model)}`, body)

/** Asistan sağlığı (ADR-032): tüm kurumlar, eşik aşanlar önce; yalnızca sayılar. */
export const assistantHealthQueryOptions = (days: number) =>
  queryOptions({
    queryKey: opsKeys.health(days),
    queryFn: ({ signal }) => api.get<OpsAssistantHealthList>(`/ops/assistant-health?days=${days}`, { signal }),
    staleTime: STALE.short,
  })

export const tenantAssistantHealthQueryOptions = (slug: string, days: number) =>
  queryOptions({
    queryKey: opsKeys.tenantHealth(slug, days),
    queryFn: ({ signal }) =>
      api.get<AssistantHealthReport>(`/ops/tenants/${encodeURIComponent(slug)}/assistant-health?days=${days}`, {
        signal,
      }),
    staleTime: STALE.short,
  })

/** Kurum kısıtları (ADR-032 › 3b): varsayılan, kuruma özel, etkin; tek seferde en çok 2×. */
export const tenantLimitsQueryOptions = (slug: string) =>
  queryOptions({
    queryKey: opsKeys.tenantLimits(slug),
    queryFn: ({ signal }) => api.get<OpsLimits>(`/ops/tenants/${encodeURIComponent(slug)}/limits`, { signal }),
  })

export const setTenantLimit = ({
  slug,
  key,
  value,
  reason,
}: {
  slug: string
  key: string
  value: number
  reason: string
}) => api.put<void>(`/ops/tenants/${encodeURIComponent(slug)}/limits/${encodeURIComponent(key)}`, { value, reason })

export const resetTenantLimit = ({ slug, key, reason }: { slug: string; key: string; reason: string }) =>
  api.post<void>(`/ops/tenants/${encodeURIComponent(slug)}/limits/${encodeURIComponent(key)}/reset`, { reason })

/** Kurum SSO'su (ADR-034): bekleyen istekler önce, sonra canlı bağlantılar. Sır hiç dönmez. */
export const ssoQueueQueryOptions = queryOptions({
  queryKey: opsKeys.sso,
  queryFn: ({ signal }) => api.get<OpsSsoRow[]>("/ops/sso", { signal }),
})

export const tenantSsoQueryOptions = (slug: string) =>
  queryOptions({
    queryKey: opsKeys.tenantSso(slug),
    queryFn: ({ signal }) => api.get<OpsSsoDetail>(`/ops/tenants/${encodeURIComponent(slug)}/sso`, { signal }),
  })

export const approveSso = ({ slug }: { slug: string }) =>
  api.post<void>(`/ops/tenants/${encodeURIComponent(slug)}/sso/approve`, { note: null })

export const rejectSso = ({ slug, reason }: { slug: string; reason: string }) =>
  api.post<void>(`/ops/tenants/${encodeURIComponent(slug)}/sso/reject`, { reason })

export const removeSso = ({ slug, reason }: { slug: string; reason: string }) =>
  api.post<void>(`/ops/tenants/${encodeURIComponent(slug)}/sso/remove`, { reason })

// Merkezi telaffuz sözlüğü (ADR-088 ek): bütün kurumlarda geçerli, kurum görmez
export const centralLexiconQueryOptions = queryOptions({
  queryKey: opsKeys.centralLexicon,
  queryFn: ({ signal }) => api.get<OpsCentralLexicon[]>("/ops/voice/lexicon", { signal }),
})

export const addCentralTerm = (body: OpsCentralLexiconInput) => api.post<OpsCentralLexicon>("/ops/voice/lexicon", body)

export const updateCentralTerm = ({ id, body }: { id: string; body: OpsCentralLexiconInput }) =>
  api.put<OpsCentralLexicon>(`/ops/voice/lexicon/${encodeURIComponent(id)}`, body)

export const deleteCentralTerm = (id: string) => api.delete<void>(`/ops/voice/lexicon/${encodeURIComponent(id)}`)

// Bekleme ifadeleri (göç 0096): merkezi varsayılanlar; satırlar sabit, yalnızca güncellenir
export const waitPhrasesQueryOptions = queryOptions({
  queryKey: opsKeys.waitPhrases,
  queryFn: ({ signal }) => api.get<OpsWaitPhrase[]>("/ops/wait-phrases", { signal }),
})

export const updateWaitPhrase = ({
  kind,
  status,
  phrases,
}: {
  kind: OpsWaitPhrase["kind"]
  status: OpsWaitPhrase["status"]
  phrases: string[]
}) => api.put<OpsWaitPhrase>(`/ops/wait-phrases/${encodeURIComponent(kind)}`, { status, phrases })
