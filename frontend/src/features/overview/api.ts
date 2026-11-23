import { queryOptions } from "@tanstack/react-query"

import { api } from "@/lib/api-client"
import type { Activity, ServiceStatus } from "./types"
import { POLL } from "@/lib/query-timing"

export const statusQueryOptions = queryOptions({
  queryKey: ["overview", "status"] as const,
  queryFn: ({ signal }) => api.get<ServiceStatus[]>("/status", { signal }),
  refetchInterval: POLL.slow,
  refetchIntervalInBackground: false,
})

export const activityQueryOptions = queryOptions({
  queryKey: ["overview", "activity"] as const,
  queryFn: ({ signal }) => api.get<Activity[]>("/activity", { signal }),
})
