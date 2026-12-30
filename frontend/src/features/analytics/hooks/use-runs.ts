import { useInfiniteQuery, useQuery } from "@tanstack/react-query"

import { runContentQueryOptions, runQueryOptions, runsPage, usageKeys, type RunFilters } from "../api"

const PAGE = 50

export function useRuns(filters: RunFilters) {
  return useInfiniteQuery({
    queryKey: usageKeys.runs(filters),
    queryFn: ({ pageParam, signal }) => runsPage(filters, pageParam, signal),
    initialPageParam: undefined as string | undefined,
    getNextPageParam: (last) => (last.length === PAGE ? last[last.length - 1].started_at : undefined),
  })
}

export const useRun = (id: string) => useQuery(runQueryOptions(id))

/** İçerik; izin yoksa ya da koşu okunamadıysa istenmez. */
export const useRunContent = (id: string, enabled: boolean) => useQuery({ ...runContentQueryOptions(id), enabled })
