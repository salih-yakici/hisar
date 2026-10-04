import { queryOptions } from "@tanstack/react-query"

import { api } from "@/lib/api-client"
import type { Usage } from "./types"

export const usageKeys = {
  range: (start: string, end: string) => ["usage", start, end] as const,
}

/** LiteLLM verisi dakikalar içinde güncellenir; panelde sık yenilemeye gerek yok. */
export const usageQueryOptions = (start: string, end: string) =>
  queryOptions({
    queryKey: usageKeys.range(start, end),
    queryFn: ({ signal }) =>
      api.get<Usage>(`/usage?start=${encodeURIComponent(start)}&end=${encodeURIComponent(end)}`, { signal }),
    staleTime: 60_000,
  })
