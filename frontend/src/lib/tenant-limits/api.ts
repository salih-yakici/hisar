/** Kurum bilgisi (/tenants/me) ve kısıtları: Ayarlar › Kurum ile aynı uç ve aynı önbellek anahtarı (özellikler
 * birbirini import etmez; grup seçici ve grup ağacı kurumun kısıtını buradan okur). */
import { queryOptions } from "@tanstack/react-query"

import { api } from "@/lib/api-client"
import { API_BASE } from "@/lib/auth-urls"
import type { components } from "@/lib/api-types.gen"

export const tenantMeKeys = {
  me: ["tenant", "me"] as const,
}

export type TenantMe = components["schemas"]["TenantMeOut"]

export const tenantQueryOptions = queryOptions({
  queryKey: tenantMeKeys.me,
  queryFn: ({ signal }) => api.get<TenantMe>("/tenants/me", { signal }),
})

/** Kurum logosunun adresi (IKK). Yol her kurumda aynı: sürüm adreste, başka kurumun önbellekteki logosu gelmez. */
export const tenantLogoUrl = (version: string) => `${API_BASE}/tenants/me/logo.webp?v=${encodeURIComponent(version)}`
