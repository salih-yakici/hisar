import { QueryClient } from "@tanstack/react-query"
import { STALE } from "@/lib/query-timing"

export function createQueryClient() {
  return new QueryClient({
    defaultOptions: {
      queries: { staleTime: STALE.base, retry: 1, refetchOnWindowFocus: false },
    },
  })
}
