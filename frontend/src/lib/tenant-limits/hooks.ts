import { useQuery } from "@tanstack/react-query"
import { useMemo } from "react"

import { tenantQueryOptions } from "./api"
import { TENANT_LIMITS_DEFAULT, type TenantLimits } from "./defaults"

/** Kurumun kısıtları (`/tenants/me` limits): yüklenene kadar önerilen varsayılan (`defaults.ts`). */
export function useTenantLimits(): TenantLimits {
  const limits = useQuery(tenantQueryOptions).data?.limits
  // Yanıtta olmayan ad varsayılana düşer; nesne kimliği yanıt değişmedikçe aynı (şema fabrikası yeniden kurulmaz)
  return useMemo(() => (limits ? { ...TENANT_LIMITS_DEFAULT, ...limits } : TENANT_LIMITS_DEFAULT), [limits])
}

/** Kurumun grup kısıtları: kaynak başına kademe başına grup ve grup ağacının derinliği (YT3 K11). */
export function useGroupLimits(): { resourceGroupsMax: number; groupDepthMax: number } {
  const limits = useTenantLimits()
  return { resourceGroupsMax: limits.resource_groups_max, groupDepthMax: limits.group_depth_max }
}

/** Kurumun saat dilimi (DZ3 A5; IANA adı, /tenants/me): görev saatleri bu dilimle. Yüklenene kadar undefined. */
export function useTenantTimezone(): string | undefined {
  return useQuery(tenantQueryOptions).data?.timezone
}

/** Kurumda sohbette resim açık mı (GR, `limits.image_input_allowed`): kısıt gelmezse ya da kurum yüklenmeden kapalı
 * (önerilen varsayılana düşmez; asıl yaptırım sunucuda). */
export function useImageInputAllowed(): boolean {
  return useQuery(tenantQueryOptions).data?.limits.image_input_allowed === 1
}

/** Kurumda kişisel projeler açık mı (KPA): genel asistan açık ve kişi başına sınır 0'dan büyük. Kurum yüklenmeden
 * kapalı: menü girişi açılıp kaybolmaz (asıl yaptırım sunucuda). */
export function useProjectsEnabled(): boolean {
  const generalAssistant = useQuery(tenantQueryOptions).data?.general_assistant
  const max = useTenantLimits().projects_per_user
  return generalAssistant === true && max > 0
}
