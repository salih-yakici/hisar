import { useQuery } from "@tanstack/react-query"

import { collectionsListQueryOptions } from "./api"

/**
 * Koleksiyon seçeneklerinin listesi. "Yeni sekmede oluştur" bağlantılarından dönünce liste tazelensin
 * (genel ayar: odakta tazeleme kapalı).
 */
export const useCollectionChoices = () => useQuery({ ...collectionsListQueryOptions, refetchOnWindowFocus: true })
