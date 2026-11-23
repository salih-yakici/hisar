import { api } from "@/lib/api-client"
import type { components } from "@/lib/api-types.gen"

export type AccessEvent = components["schemas"]["AccessEventOut"]
export type AccessPerson = components["schemas"]["AccessPersonOut"]

/** Süzgeçler (EG): kişi kimliği, rol anahtarı, grup yolu, başlangıç tarihi (YYYY-AA-GG). */
export interface AccessHistoryFilters {
  user?: string
  role?: components["schemas"]["RoleOut"]["key"]
  group?: string
  since?: string
}

export const ACCESS_HISTORY_PAGE = 50

export const accessHistoryKeys = {
  all: ["settings", "access-history"] as const,
  list: (f: AccessHistoryFilters) => ["settings", "access-history", f] as const,
}

export function accessHistoryPage(f: AccessHistoryFilters, before: number | undefined, signal?: AbortSignal) {
  const params = new URLSearchParams({ limit: String(ACCESS_HISTORY_PAGE) })
  if (f.user) params.set("user", f.user)
  if (f.role) params.set("role", f.role)
  if (f.group) params.set("group", f.group)
  if (f.since) params.set("since", new Date(`${f.since}T00:00:00`).toISOString())
  if (before !== undefined) params.set("before", String(before))
  return api.get<AccessEvent[]>(`/settings/access-history?${params}`, { signal })
}
