import { useInfiniteQuery } from "@tanstack/react-query"

import { ACCESS_HISTORY_PAGE, accessHistoryKeys, accessHistoryPage, type AccessHistoryFilters } from "./api"

/** Erişim geçmişi (EG): yeniden eskiye, imleç son satırın `id`'si; sayfa dolu gelmezse son. */
export function useAccessHistory(filters: AccessHistoryFilters, enabled = true) {
  return useInfiniteQuery({
    queryKey: accessHistoryKeys.list(filters),
    queryFn: ({ pageParam, signal }) => accessHistoryPage(filters, pageParam, signal),
    initialPageParam: undefined as number | undefined,
    getNextPageParam: (last) => (last.length === ACCESS_HISTORY_PAGE ? last[last.length - 1].id : undefined),
    enabled,
  })
}
