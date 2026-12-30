import { useQuery } from "@tanstack/react-query"
import { useMemo } from "react"
import { useTranslation } from "react-i18next"

import { BUILTIN_ASSISTANTS, GENERAL_ASSISTANT } from "@/lib/builtin-assistants"
import { tenantLogoUrl, tenantQueryOptions } from "./api"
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

/** Kurum koşu ayrıntısını kaydediyorsa (KAY, ADR-112) çalışana not; kaydetmiyorsa undefined. */
export function useRunDetailNotice(): string | undefined {
  const { t } = useTranslation()
  return useQuery(tenantQueryOptions).data?.run_detail
    ? t(
        "Kurumun, asistanların çalıştırdığı komutları, aramaları ve sonuçlarını maskeleyerek denetim için saklıyor; sorun ve cevabın gösterilmez. Sohbetini silsen de bu kayıt süresi dolana kadar kalır."
      )
    : undefined
}

/** Geçmiş panelinin gizlilik cümlesi: koşu ayrıntısı kaydı açıkken not da yazar (KAY). */
export function useHistoryPrivacy(): string {
  const { t } = useTranslation()
  const recorded = useRunDetailNotice()
  return recorded
    ? `${t("Sohbetlerini yalnızca sen görürsün.")} ${recorded}`
    : t("Sohbetlerini yalnızca sen görürsün; kurum yöneticisi sorularını ve cevaplarını göremez.")
}

/** Kurumun genel asistana verdiği ad ve simge (IKK). Ad verilmemişse (ya da kurum yüklenmeden) `given` yok, `name`
 * "Genel asistan"; simge yoksa yerleşik simge. */
export function useGeneralIdentity(): { name: string; given?: string; avatar: string | null } {
  const { t } = useTranslation()
  const tenant = useQuery(tenantQueryOptions).data
  const given = tenant?.general_assistant_name ?? undefined
  return { name: given ?? t("Genel asistan"), given, avatar: tenant?.general_assistant_avatar ?? null }
}

/** Yerleşik asistanlar, ekrandaki adlarıyla (süzgeç ve ayrıntı); genel asistan kurumun verdiği ad ve simgeyle. */
export function useBuiltinAssistants(): { slug: string; name: string; avatar: string | null }[] {
  const { t } = useTranslation()
  const { name, avatar } = useGeneralIdentity()
  return BUILTIN_ASSISTANTS.map(({ slug, key }) =>
    slug === GENERAL_ASSISTANT ? { slug, name, avatar } : { slug, name: t(key), avatar: null }
  )
}

/** Kurum logosunun adresi; logo yoksa ya da kurum yüklenmeden undefined. */
export function useTenantLogoUrl(): string | undefined {
  const version = useQuery(tenantQueryOptions).data?.logo
  return version ? tenantLogoUrl(version) : undefined
}
