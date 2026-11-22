import { useQuery } from "@tanstack/react-query"

import { tenantQueryOptions } from "./api"

/** Önerilen varsayılanlar (limits.toml); kurumun değeri /tenants/me limits (sunucu da uygular). */
export const RESOURCE_GROUPS_MAX_DEFAULT = 20
export const GROUP_DEPTH_MAX_DEFAULT = 4

export type GroupLimits = { resourceGroupsMax: number; groupDepthMax: number }

/** Kısıtlar yüklenene kadar (ya da yanıtta yoksa) varsayılan; asıl denetim sunucuda. */
export function groupLimitsOf(limits: Record<string, number> | undefined): GroupLimits {
  return {
    resourceGroupsMax: limits?.resource_groups_max ?? RESOURCE_GROUPS_MAX_DEFAULT,
    groupDepthMax: limits?.group_depth_max ?? GROUP_DEPTH_MAX_DEFAULT,
  }
}

/** Kurumun grup kısıtları: kaynak başına kademe başına grup ve grup ağacının derinliği (YT3 K11). */
export function useGroupLimits(): GroupLimits {
  const tenant = useQuery(tenantQueryOptions)
  return groupLimitsOf(tenant.data?.limits)
}

/** Kurumun saat dilimi (DZ3 A5; IANA adı, /tenants/me): görev saatleri bu dilimle. Yüklenene kadar undefined. */
export function useTenantTimezone(): string | undefined {
  return useQuery(tenantQueryOptions).data?.timezone
}
