import { queryOptions, useQuery } from "@tanstack/react-query"

import { api } from "@/lib/api-client"
import type { components } from "@/lib/api-types.gen"

export type ModelInfo = components["schemas"]["ModelOut"]
export type ModelRole = ModelInfo["role"]

/** Rol → API'de kullanılan ad (sunucuda infra/models.toml, ADR-026). Ad değişince sayfa yenilenince gelir. */
export const modelsQueryOptions = queryOptions({
  queryKey: ["models"],
  queryFn: ({ signal }) => api.get<ModelInfo[]>("/playground/models", { signal }),
  staleTime: Infinity,
})

/** Yüklenene kadar ad yok (yanlış ad göstermek yerine boş): çağıran rol etiketini gösterir. */
export function useModelNames(): Partial<Record<ModelRole, string>> {
  const { data } = useQuery(modelsQueryOptions)
  return Object.fromEntries((data ?? []).map((m) => [m.role, m.name]))
}
