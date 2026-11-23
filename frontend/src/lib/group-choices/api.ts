/** Grup seçicisinin listesi (YT3): Ayarlar › Gruplar ile aynı uç ve aynı önbellek anahtarı (özellikler birbirini
 * import etmez; seçici koleksiyon, asistan, bağlantı ve ses ekranlarında ortak). */
import { queryOptions } from "@tanstack/react-query"

import { api } from "@/lib/api-client"
import type { components } from "@/lib/api-types.gen"
import { STALE } from "@/lib/query-timing"

export type GroupChoice = components["schemas"]["GroupOut"]

export const groupChoicesQueryOptions = queryOptions({
  queryKey: ["settings", "groups"] as const,
  queryFn: ({ signal }) => api.get<GroupChoice[]>("/settings/groups", { signal }),
  staleTime: STALE.short,
  retry: false, // grup listesi `users.view` ister; yetkisiz kişide seçici serbest yazıma düşer
})
