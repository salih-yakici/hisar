import { queryOptions } from "@tanstack/react-query"

import { api } from "@/lib/api-client"
import type { QuestionInsights, TenantMe } from "./types"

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
