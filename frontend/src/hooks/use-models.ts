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

export type AvailableModel = components["schemas"]["AvailableModelOut"]

/** Kurumun asistanda ve playground'da seçebileceği modeller (H18): rol saklanır, ekranda modelin gerçek adı. */
export const availableModelsQueryOptions = queryOptions({
  queryKey: ["models", "available"],
  queryFn: ({ signal }) => api.get<AvailableModel[]>("/models", { signal }),
  staleTime: Infinity,
})

export function useAvailableModels(): AvailableModel[] {
  return useQuery(availableModelsQueryOptions).data ?? []
}

/** Rol → gösterilen ad (modelin gerçek adı); liste yüklenmeden ya da artık olmayan rolde rolün kendisi. */
export function useModelLabel(): (role: string) => string {
  const models = useAvailableModels()
  return (role) => models.find((m) => m.role === role)?.name ?? role
}
