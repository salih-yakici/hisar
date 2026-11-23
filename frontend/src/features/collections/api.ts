import { queryOptions } from "@tanstack/react-query"

import { api, apiUpload } from "@/lib/api-client"
import type { PendingApproval } from "@/lib/change-request"
import type {
  Collection,
  CollectionImpact,
  CollectionCreateIn,
  CollectionUpdateIn,
  DocumentContent,
  DocumentItem,
  DocumentUpload,
  SearchResult,
  Trash,
} from "./types"
import { POLL, STALE } from "@/lib/query-timing"

export const collectionKeys = {
  all: ["collections"] as const,
  documents: (id: string) => ["collections", id, "documents"] as const,
  content: (documentId: string, version: number) => ["documents", documentId, "content", version] as const,
  trash: (id: string) => ["collections", id, "trash"] as const,
  impact: (id: string) => ["collections", id, "archive-impact"] as const,
}

const path = (id: string) => `/collections/${encodeURIComponent(id)}`

/** İşlenen doküman varken liste kendini yeniler (docs/10: durum canlı, ekran kilitlenmez). */

export const collectionsQueryOptions = queryOptions({
  queryKey: collectionKeys.all,
  queryFn: ({ signal }) => api.get<Collection[]>("/collections", { signal }),
})

export const documentsQueryOptions = (collectionId: string) =>
  queryOptions({
    queryKey: collectionKeys.documents(collectionId),
    queryFn: ({ signal }) =>
      api.get<DocumentItem[]>(`/collections/${encodeURIComponent(collectionId)}/documents`, { signal }),
    refetchInterval: (query) =>
      query.state.data?.some((d) => d.status === "pending" || d.status === "processing") ? POLL.active : false,
    refetchIntervalInBackground: false,
  })

/** İndekslenmiş metin; sürüm anahtarda — yeni sürüm yüklenince eski içerik gösterilmez. */
export const documentContentQueryOptions = (documentId: string, version: number) =>
  queryOptions({
    queryKey: collectionKeys.content(documentId, version),
    queryFn: ({ signal }) =>
      api.get<DocumentContent>(`/documents/${encodeURIComponent(documentId)}/content`, { signal }),
    staleTime: STALE.catalog,
  })

export const createCollection = (body: CollectionCreateIn) => api.post<Collection>("/collections", body)

export const updateCollection = ({ id, body }: { id: string; body: CollectionUpdateIn }) =>
  api.patch<Collection>(`/collections/${encodeURIComponent(id)}`, body)

/** Etki ekranı (YT3 K12 b): bağlı asistanlar, doküman / Silinenler sayısı, alımı süren doküman (arşivi engeller). */
export const collectionImpactQueryOptions = (id: string) =>
  queryOptions({
    queryKey: collectionKeys.impact(id),
    queryFn: ({ signal }) => api.get<CollectionImpact>(`${path(id)}/archive-impact`, { signal }),
    staleTime: 0,
  })

export const archiveCollection = (id: string) => api.post<void>(`${path(id)}/archive`)
export const unarchiveCollection = (id: string) => api.post<void>(`${path(id)}/unarchive`)

/** Kalıcı silme yalnızca arşivden; kademeyle silmede dört göz açıksa 202 + istek (onaya gider). */
export const deleteCollection = (id: string) => api.delete<void | PendingApproval>(path(id))

/** Silinenler (YT3 K12 c): `retention_days` gün geri alınır, süre dolunca kalıcı silinir. */
export const trashQueryOptions = (id: string) =>
  queryOptions({
    queryKey: collectionKeys.trash(id),
    queryFn: ({ signal }) => api.get<Trash>(`${path(id)}/trash`, { signal }),
  })

export const restoreDocument = (id: string) => api.post<DocumentItem>(`/documents/${encodeURIComponent(id)}/restore`)

/** Hemen kalıcı imha (KVKK; yalnızca `knowledge.collections.delete`). */
export const purgeDocument = (id: string) => api.delete<void>(`/documents/${encodeURIComponent(id)}?purge=true`)

export const uploadDocument = (vars: { collectionId: string; file: File; onProgress?: (f: number) => void }) =>
  apiUpload<DocumentUpload>(`/collections/${encodeURIComponent(vars.collectionId)}/documents`, vars.file, {
    onProgress: vars.onProgress,
  })

export const deleteDocument = (id: string) => api.delete<void>(`/documents/${encodeURIComponent(id)}`)

export const searchCollection = ({ collectionId, query }: { collectionId: string; query: string }) =>
  api.post<SearchResult>(`/collections/${encodeURIComponent(collectionId)}/search`, { query })
