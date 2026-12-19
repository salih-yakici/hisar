import { queryOptions } from "@tanstack/react-query"

import { api } from "@/lib/api-client"
import type { components } from "@/lib/api-types.gen"

export const memoryKeys = {
  all: ["memory"] as const,
  settings: ["memory", "settings"] as const,
}

export type MemoryNote = components["schemas"]["MemoryOut"]
export type MemorySettings = components["schemas"]["MemorySettingsOut"]
export type MemorySettingsInput = components["schemas"]["MemorySettingsIn"]

/** Kapsam: kullanıcının kendi belleği (`null`) ya da bir asistanın belleği. */
const base = (assistantId: string | null) =>
  assistantId ? `/assistants/${encodeURIComponent(assistantId)}/memory` : "/memory"

export const memoryKey = (assistantId: string | null) => ["memory", assistantId ?? "mine"] as const

export const memoryQueryOptions = (assistantId: string | null) =>
  queryOptions({
    queryKey: memoryKey(assistantId),
    queryFn: ({ signal }) => api.get<MemoryNote[]>(base(assistantId), { signal }),
  })

export const memorySettingsQueryOptions = queryOptions({
  queryKey: memoryKeys.settings,
  queryFn: ({ signal }) => api.get<MemorySettings>("/memory/settings", { signal }),
})

export const editNote = (v: { assistantId: string | null; key: string; note: string }) =>
  api.put<void>(`${base(v.assistantId)}/${encodeURIComponent(v.key)}`, { note: v.note })

export const forgetNote = (v: { assistantId: string | null; key: string }) =>
  api.delete<void>(`${base(v.assistantId)}/${encodeURIComponent(v.key)}`)

export const forgetAll = () => api.delete<void>("/memory")

/** `general_chat` verilmezse saklı değer korunur (GY); yanıt saklı durumu döner. */
export const saveMemorySettings = (body: MemorySettingsInput) => api.put<MemorySettings>("/memory/settings", body)
