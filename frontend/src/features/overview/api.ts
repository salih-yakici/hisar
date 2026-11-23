import { queryOptions } from "@tanstack/react-query"

import { api } from "@/lib/api-client"
import type { Activity, ServiceStatus } from "./types"
import { POLL } from "@/lib/query-timing"

export const overviewKeys = {
  status: ["overview", "status"] as const,
  activity: ["overview", "activity"] as const,
}

export const statusQueryOptions = queryOptions({
  queryKey: overviewKeys.status,
  queryFn: ({ signal }) => api.get<ServiceStatus[]>("/status", { signal }),
  refetchInterval: POLL.slow,
  refetchIntervalInBackground: false,
})

export const activityQueryOptions = queryOptions({
  queryKey: overviewKeys.activity,
  queryFn: ({ signal }) => api.get<Activity[]>("/activity", { signal }),
})
