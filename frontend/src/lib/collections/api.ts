/** Koleksiyon listesi: koleksiyon ekranı ve asistan formu aynı uç, aynı anahtar. */
import { queryOptions } from "@tanstack/react-query"

import { api } from "@/lib/api-client"
import type { Collection } from "./types"

export const collectionsKeys = {
  all: ["collections"] as const,
}

export const collectionsListQueryOptions = queryOptions({
  queryKey: collectionsKeys.all,
  queryFn: ({ signal }) => api.get<Collection[]>("/collections", { signal }),
})
