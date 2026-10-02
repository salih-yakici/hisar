import { useQuery } from "@tanstack/react-query"

import { tenantQueryOptions } from "../api"

export function useTenant() {
  return useQuery(tenantQueryOptions)
}
