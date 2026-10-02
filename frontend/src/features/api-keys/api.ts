import { queryOptions } from "@tanstack/react-query"

import { api } from "@/lib/api-client"
import type { ApiKey, ApiKeyCreated, ApiKeyCreateIn } from "./types"

export const apiKeyKeys = {
  all: ["api-keys"] as const,
}

export const apiKeysQueryOptions = queryOptions({
  queryKey: apiKeyKeys.all,
  queryFn: ({ signal }) => api.get<ApiKey[]>("/api-keys", { signal }),
})

/** Idempotency-Key: aynı diyalogdan çift gönderim ikinci anahtar üretmez (docs/03). */
export const createApiKey = ({ body, idempotencyKey }: { body: ApiKeyCreateIn; idempotencyKey: string }) =>
  api.post<ApiKeyCreated>("/api-keys", body, { headers: { "Idempotency-Key": idempotencyKey } })

export const deleteApiKey = (id: string) => api.delete<void>(`/api-keys/${encodeURIComponent(id)}`)
