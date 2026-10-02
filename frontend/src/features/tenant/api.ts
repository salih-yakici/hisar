import { queryOptions } from "@tanstack/react-query"

import { api } from "@/lib/api-client"
import type { TenantMe } from "./types"

export const tenantQueryOptions = queryOptions({
  queryKey: ["tenant", "me"] as const,
  queryFn: ({ signal }) => api.get<TenantMe>("/tenants/me", { signal }),
})
