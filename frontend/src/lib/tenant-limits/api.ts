/** Kurum bilgisi (/tenants/me) ve kısıtları: Ayarlar › Kurum ile aynı uç ve aynı önbellek anahtarı (özellikler
 * birbirini import etmez; grup seçici ve grup ağacı kurumun kısıtını buradan okur). */
import { queryOptions } from "@tanstack/react-query"

import { api } from "@/lib/api-client"
import type { components } from "@/lib/api-types.gen"

export type TenantMe = components["schemas"]["TenantMeOut"]

export const tenantQueryOptions = queryOptions({
  queryKey: ["tenant", "me"] as const,
  queryFn: ({ signal }) => api.get<TenantMe>("/tenants/me", { signal }),
})
