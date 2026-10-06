import { queryOptions } from "@tanstack/react-query"

import { api } from "@/lib/api-client"
import type { AssistantHealthReport, Usage } from "./types"

export const usageKeys = {
  range: (start: string, end: string) => ["usage", start, end] as const,
  health: (start: string, end: string) => ["usage", "assistant-health", start, end] as const,
}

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
