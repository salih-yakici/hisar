/** Model kataloğu (rol → ad, kurumun seçebileceği modeller): tipler ve sorgular. Özellikler arası ortak (F1). */
import { queryOptions } from "@tanstack/react-query"

import { api } from "@/lib/api-client"
import type { components } from "@/lib/api-types.gen"
import { STALE } from "@/lib/query-timing"

const modelKeys = {
  all: ["models"] as const,
  available: ["models", "available"] as const,
}

export type ModelInfo = components["schemas"]["ModelOut"]
export type ModelRole = ModelInfo["role"]

/** Rol → API'de kullanılan ad (sunucuda infra/models.toml, ADR-026). Ad değişince sayfa yenilenince gelir. */
export const modelsQueryOptions = queryOptions({
  queryKey: modelKeys.all,
  queryFn: ({ signal }) => api.get<ModelInfo[]>("/playground/models", { signal }),
  staleTime: STALE.immutable,
})

export type AvailableModel = components["schemas"]["AvailableModelOut"]

/** Kurumun asistanda ve playground'da seçebileceği modeller (H18): rol saklanır, ekranda modelin gerçek adı. */
export const availableModelsQueryOptions = queryOptions({
  queryKey: modelKeys.available,
  queryFn: ({ signal }) => api.get<AvailableModel[]>("/models", { signal }),
  staleTime: STALE.immutable,
})

/** Playground'da seçilen rol (strong, medium…): izinli olanlar GET /models (H18). */
export type PlaygroundModel = string
