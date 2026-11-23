import { queryOptions } from "@tanstack/react-query"

import { api } from "@/lib/api-client"
import type { components } from "@/lib/api-types.gen"
import { STALE } from "@/lib/query-timing"

/** Skill deposu (ADR-045): platform skill'leri salt okunur; kurum skill'leri taslak → yayın → sürümler. */
export type PlatformSkill = components["schemas"]["PlatformSkillOut"]
export type TenantSkill = components["schemas"]["TenantSkillOut"]
export type SkillInput = components["schemas"]["SkillIn"]
export type SkillVersion = components["schemas"]["SkillVersionOut"]
export type SkillVersionDetail = components["schemas"]["SkillVersionDetailOut"]
export type ScanWarning = components["schemas"]["ScanWarningOut"]
export type SkillUsage = components["schemas"]["SkillUsageOut"]

const enc = encodeURIComponent

export const skillKeys = {
  tenant: ["skills"] as const,
  one: (slug: string) => ["skills", slug] as const,
  platform: ["catalog", "skills", "platform"] as const,
  available: ["catalog", "skills"] as const, // asistan formunun listesi (yayınlanınca tazelenir),
  versions: (slug: string) => ["skills", slug, "versions"] as const,
  version: (slug: string, version: number) => ["skills", slug, "versions", version] as const,
  scan: (slug: string) => ["skills", slug, "scan"] as const,
  usage: (slug: string) => ["skills", slug, "usage"] as const,
}

export const platformSkillsQueryOptions = queryOptions({
  queryKey: skillKeys.platform,
  queryFn: ({ signal }) => api.get<PlatformSkill[]>("/catalog/skills/platform", { signal }),
  staleTime: STALE.catalog,
})

export const tenantSkillsQueryOptions = queryOptions({
  queryKey: skillKeys.tenant,
  queryFn: ({ signal }) => api.get<TenantSkill[]>("/skills", { signal }),
})

export const tenantSkillQueryOptions = (slug: string) =>
  queryOptions({
    queryKey: skillKeys.one(slug),
    queryFn: ({ signal }) => api.get<TenantSkill>(`/skills/${enc(slug)}`, { signal }),
  })

export const skillVersionsQueryOptions = (slug: string) =>
  queryOptions({
    queryKey: skillKeys.versions(slug),
    queryFn: ({ signal }) => api.get<SkillVersion[]>(`/skills/${enc(slug)}/versions`, { signal }),
  })

export const skillVersionQueryOptions = (slug: string, version: number) =>
  queryOptions({
    queryKey: skillKeys.version(slug, version),
    queryFn: ({ signal }) => api.get<SkillVersionDetail>(`/skills/${enc(slug)}/versions/${version}`, { signal }),
    staleTime: STALE.immutable, // sürüm değişmez
  })

export const skillScanQueryOptions = (slug: string) =>
  queryOptions({
    queryKey: skillKeys.scan(slug),
    queryFn: ({ signal }) => api.get<ScanWarning[]>(`/skills/${enc(slug)}/scan`, { signal }),
  })

export const skillUsageQueryOptions = (slug: string) =>
  queryOptions({
    queryKey: skillKeys.usage(slug),
    queryFn: ({ signal }) => api.get<SkillUsage[]>(`/skills/${enc(slug)}/usage`, { signal }),
  })

export const createSkill = (body: SkillInput & { slug: string }) => api.post<TenantSkill>("/skills", body)
export const updateSkill = ({ slug, body }: { slug: string; body: SkillInput }) =>
  api.put<TenantSkill>(`/skills/${enc(slug)}`, body)
export const deleteSkill = (slug: string) => api.delete<void>(`/skills/${enc(slug)}`)
export const publishSkill = ({ slug, note }: { slug: string; note: string }) =>
  api.post<TenantSkill>(`/skills/${enc(slug)}/publish`, { note })
export const restoreSkill = ({ slug, version }: { slug: string; version: number }) =>
  api.post<TenantSkill>(`/skills/${enc(slug)}/versions/${version}/restore`, {})
