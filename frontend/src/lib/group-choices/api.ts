/** Grup seçicisinin listesi (YT3): Ayarlar › Gruplar ile aynı uç ve aynı önbellek anahtarı (özellikler birbirini
 * import etmez; seçici koleksiyon, asistan, bağlantı ve ses ekranlarında ortak). */
import { queryOptions } from "@tanstack/react-query"

import { api } from "@/lib/api-client"
import type { components } from "@/lib/api-types.gen"
import { STALE } from "@/lib/query-timing"

/** Kurum grubu (Ayarlar › Gruplar, erişim seçicisi ve grup ağacı aynı tip). */
export type Group = components["schemas"]["GroupOut"]

export const groupKeys = {
  all: ["settings", "groups"] as const,
}

export const groupChoicesQueryOptions = queryOptions({
  queryKey: groupKeys.all,
  queryFn: ({ signal }) => api.get<Group[]>("/settings/groups", { signal }),
  staleTime: STALE.short,
  retry: false, // grup listesi `users.view` ister; yetkisiz kişide seçici serbest yazıma düşer
})
