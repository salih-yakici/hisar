import { useQuery } from "@tanstack/react-query"

import { collectionsListQueryOptions } from "./api"

/**
 * Koleksiyon seçeneklerinin listesi. "Yeni sekmede oluştur" bağlantılarından dönünce liste tazelensin
 * (genel ayar: odakta tazeleme kapalı).
 */
export const useCollectionChoices = () => useQuery({ ...collectionsListQueryOptions, refetchOnWindowFocus: true })

/** Koleksiyon listede yok mu (silinmiş ya da erişim kalkmış; liste sohbetle aynı erişim kuralını kullanır). `id` yoksa
 * sorulmaz; liste okunamazsa ya da yenileniyorsa yok sayılmaz. */
export function useCollectionGone(id: string | undefined) {
  const list = useQuery({ ...collectionsListQueryOptions, enabled: id !== undefined })
  return {
    checking: id !== undefined && list.isPending,
    gone: id !== undefined && !list.isFetching && list.isSuccess && !list.data.some((c) => c.id === id),
  }
}
