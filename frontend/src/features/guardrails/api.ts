import { queryOptions } from "@tanstack/react-query"

import { api } from "@/lib/api-client"
import type { GuardrailPreview, Guardrails, GuardrailsInput } from "./types"

export const guardrailKeys = { all: ["guardrails"] as const }

export const guardrailsQueryOptions = queryOptions({
  queryKey: guardrailKeys.all,
  queryFn: ({ signal }) => api.get<Guardrails>("/guardrails", { signal }),
})

export const saveGuardrails = (body: GuardrailsInput) => api.put<Guardrails>("/guardrails", body)

/** Kaydedilmemiş ayarlarla "metni dene"; metin sunucuda saklanmaz. */
export const previewGuardrails = (vars: { settings: GuardrailsInput; text: string }) =>
  api.post<GuardrailPreview>("/guardrails/preview", vars)
