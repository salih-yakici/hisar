import { queryOptions } from "@tanstack/react-query"

import { api } from "@/lib/api-client"
import type { components } from "@/lib/api-types.gen"

export type SandboxDomain = components["schemas"]["SandboxDomainOut"]

const base = "/tenants/me/sandbox-domains"

export const sandboxDomainKeys = { all: ["sandbox-domains"] as const }

export const sandboxDomainsQueryOptions = queryOptions({
  queryKey: sandboxDomainKeys.all,
  queryFn: ({ signal }) => api.get<SandboxDomain[]>(base, { signal }),
})

export const addSandboxDomain = (body: { domain: string; note?: string }) => api.post<SandboxDomain>(base, body)
export const deleteSandboxDomain = (id: string) => api.delete<void>(`${base}/${encodeURIComponent(id)}`)

export type BulkAdded = components["schemas"]["SandboxDomainsBulkOut"]
export const addSandboxDomains = (body: { domains: string[]; note?: string }) =>
  api.post<BulkAdded>(`${base}/bulk`, body)
