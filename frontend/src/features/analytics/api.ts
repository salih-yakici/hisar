import { queryOptions } from "@tanstack/react-query"
import type { components } from "@/lib/api-types.gen"

import { api } from "@/lib/api-client"
import type { AssistantHealthReport, RunDetail, RunSummary, Usage } from "./types"

export const usageKeys = {
  range: (start: string, end: string) => ["usage", start, end] as const,
  health: (start: string, end: string) => ["usage", "assistant-health", start, end] as const,
  runs: (filters: RunFilters) => ["usage", "runs", filters] as const,
  run: (id: string) => ["usage", "runs", "one", id] as const,
}

/** Koşu izi süzgeçleri (ADR-050); boş alan süzmez. */
export type RunFilters = { start: string; end: string; assistant?: string; channel?: string; finish?: string }

const query = (params: Record<string, string | undefined>) =>
  new URLSearchParams(Object.entries(params).filter((e): e is [string, string] => !!e[1])).toString()

/** Koşu listesi: en yeni önce, sayfa başına 50; `before` ile daha eskiler. İçerik yok. */
export const runsPage = (filters: RunFilters, before: string | undefined, signal?: AbortSignal) =>
  api.get<RunSummary[]>(`/usage/runs?${query({ ...filters, before })}`, { signal })

export const runQueryOptions = (id: string) =>
  queryOptions({
    queryKey: usageKeys.run(id),
    queryFn: ({ signal }) => api.get<RunDetail>(`/usage/runs/${encodeURIComponent(id)}`, { signal }),
    staleTime: 5 * 60_000, // koşu satırı değişmez
  })

/** LiteLLM verisi dakikalar içinde güncellenir; panelde sık yenilemeye gerek yok. */
export const usageQueryOptions = (start: string, end: string) =>
  queryOptions({
    queryKey: usageKeys.range(start, end),
    queryFn: ({ signal }) =>
      api.get<Usage>(`/usage?start=${encodeURIComponent(start)}&end=${encodeURIComponent(end)}`, { signal }),
    staleTime: 60_000,
  })

/** Asistan sağlığı (ADR-031): içeriksiz koşu özetleri; saklama süresinden eskisi yok. */
export const assistantHealthQueryOptions = (start: string, end: string) =>
  queryOptions({
    queryKey: usageKeys.health(start, end),
    queryFn: ({ signal }) =>
      api.get<AssistantHealthReport>(
        `/usage/assistant-health?start=${encodeURIComponent(start)}&end=${encodeURIComponent(end)}`,
        { signal }
      ),
    staleTime: 60_000,
  })

/** Asistan ayrıntısı (kalite, memnuniyet, soru konuları): analitik bileşenleri okur. */
export type AssistantInsights = components["schemas"]["AssistantInsightsOut"]
