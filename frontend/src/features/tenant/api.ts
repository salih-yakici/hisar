import { queryOptions } from "@tanstack/react-query"

import { api } from "@/lib/api-client"
import type { QuestionInsights, Sso, SsoInput, TenantMe } from "./types"

export const tenantQueryOptions = queryOptions({
  queryKey: ["tenant", "me"] as const,
  queryFn: ({ signal }) => api.get<TenantMe>("/tenants/me", { signal }),
})

/** Soru konuları ayarı (ADR-033): owner/admin görür, yalnızca owner değiştirir. */
export const questionInsightsQueryOptions = queryOptions({
  queryKey: ["tenant", "question-insights"] as const,
  queryFn: ({ signal }) => api.get<QuestionInsights>("/tenants/me/question-insights", { signal }),
})

export const setQuestionInsights = (enabled: boolean) =>
  api.put<QuestionInsights>("/tenants/me/question-insights", { enabled })

/** Kurum SSO sihirbazı (ADR-034): owner/admin görür; sahibi kurar ve gönderir. Sır hiç dönmez. */
export const ssoQueryOptions = queryOptions({
  queryKey: ["tenant", "sso"] as const,
  queryFn: ({ signal }) => api.get<Sso>("/tenants/me/sso", { signal }),
})

export const saveSso = (body: SsoInput) => api.put<Sso>("/tenants/me/sso", body)
export const verifySsoDomain = () => api.post<Sso>("/tenants/me/sso/verify-domain")
export const submitSso = () => api.post<Sso>("/tenants/me/sso/submit")
export const setSsoGroups = (group_map: Record<string, string>) => api.put<Sso>("/tenants/me/sso/groups", { group_map })
export const setSsoEnabled = (enabled: boolean) => api.put<Sso>("/tenants/me/sso/enabled", { enabled })
export const withdrawSso = () => api.delete<void>("/tenants/me/sso")
