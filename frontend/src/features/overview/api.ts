import { queryOptions } from "@tanstack/react-query"

import { api } from "@/lib/api-client"
import type { Activity, ServiceStatus } from "./types"

export const statusQueryOptions = queryOptions({
  queryKey: ["overview", "status"] as const,
  queryFn: ({ signal }) => api.get<ServiceStatus[]>("/status", { signal }),
  refetchInterval: 30_000,
  refetchIntervalInBackground: false,
})

export const activityQueryOptions = queryOptions({
  queryKey: ["overview", "activity"] as const,
  queryFn: ({ signal }) => api.get<Activity[]>("/activity", { signal }),
})
