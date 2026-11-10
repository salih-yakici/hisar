import { keepPreviousData, useQuery } from "@tanstack/react-query"

import { callQueryOptions, callStatsQueryOptions, callsQueryOptions, type CallFilters } from "../api"

export const useCalls = (f: CallFilters) => useQuery({ ...callsQueryOptions(f), placeholderData: keepPreviousData })
export const useCallStats = (start: string, end: string, assistant?: string, enabled = true) =>
  useQuery({ ...callStatsQueryOptions(start, end, assistant), enabled })
export const useCall = (id: string) => useQuery(callQueryOptions(id))
