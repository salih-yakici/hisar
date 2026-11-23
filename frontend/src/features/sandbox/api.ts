import { queryOptions } from "@tanstack/react-query"

import { api } from "@/lib/api-client"
import type { components } from "@/lib/api-types.gen"

export type SandboxDomain = components["schemas"]["SandboxDomainOut"]
export type DomainKind = SandboxDomain["kind"]
export type InternetMode = components["schemas"]["SandboxInternetIO"]["mode"]

const base = "/tenants/me/sandbox-domains"

export const sandboxDomainKeys = { all: ["sandbox-domains"] as const, mode: ["sandbox-internet"] as const }

export const sandboxDomainsQueryOptions = queryOptions({
  queryKey: sandboxDomainKeys.all,
  queryFn: ({ signal }) => api.get<SandboxDomain[]>(base, { signal }),
})

export const sandboxInternetQueryOptions = queryOptions({
  queryKey: sandboxDomainKeys.mode,
  queryFn: ({ signal }) =>
    api.get<components["schemas"]["SandboxInternetIO"]>("/tenants/me/sandbox-internet", { signal }),
})

export const setSandboxInternet = (mode: InternetMode) =>
  api.put<components["schemas"]["SandboxInternetIO"]>("/tenants/me/sandbox-internet", { mode })
export const addSandboxDomain = (body: { domain: string; note?: string; kind: DomainKind }) =>
  api.post<SandboxDomain>(base, body)
export const deleteSandboxDomain = (id: string) => api.delete<void>(`${base}/${encodeURIComponent(id)}`)

export type BulkAdded = components["schemas"]["SandboxDomainsBulkOut"]
export const addSandboxDomains = (body: { domains: string[]; note?: string; kind: DomainKind }) =>
  api.post<BulkAdded>(`${base}/bulk`, body)
