import { queryOptions } from "@tanstack/react-query"

import { api, apiUpload } from "@/lib/api-client"
import type { ChatProgress } from "@/lib/chat"
import { streamChat } from "@/lib/chat-stream"
import type {
  Collection,
  CollectionCreateIn,
  CollectionUpdateIn,
  DocumentContent,
  DocumentItem,
  DocumentUpload,
  ChatIn,
  ChatOut,
  SearchResult,
} from "./types"

export const collectionKeys = {
  all: ["collections"] as const,
  documents: (id: string) => ["collections", id, "documents"] as const,
  content: (documentId: string, version: number) => ["documents", documentId, "content", version] as const,
}

/** İşlenen doküman varken liste kendini yeniler (docs/10: durum canlı, ekran kilitlenmez). */
export const ACTIVE_POLL_MS = 2000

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
      query.state.data?.some((d) => d.status === "pending" || d.status === "processing") ? ACTIVE_POLL_MS : false,
    refetchIntervalInBackground: false,
  })

/** İndekslenmiş metin; sürüm anahtarda — yeni sürüm yüklenince eski içerik gösterilmez. */
export const documentContentQueryOptions = (documentId: string, version: number) =>
  queryOptions({
    queryKey: collectionKeys.content(documentId, version),
    queryFn: ({ signal }) =>
      api.get<DocumentContent>(`/documents/${encodeURIComponent(documentId)}/content`, { signal }),
    staleTime: 5 * 60_000,
  })

export const createCollection = (body: CollectionCreateIn) => api.post<Collection>("/collections", body)

export const updateCollection = ({ id, body }: { id: string; body: CollectionUpdateIn }) =>
  api.patch<Collection>(`/collections/${encodeURIComponent(id)}`, body)

export const deleteCollection = (id: string) => api.delete<void>(`/collections/${encodeURIComponent(id)}`)

export const uploadDocument = (vars: { collectionId: string; file: File; onProgress?: (f: number) => void }) =>
  apiUpload<DocumentUpload>(`/collections/${encodeURIComponent(vars.collectionId)}/documents`, vars.file, {
    onProgress: vars.onProgress,
  })

export const deleteDocument = (id: string) => api.delete<void>(`/documents/${encodeURIComponent(id)}`)

export const searchCollection = ({ collectionId, query }: { collectionId: string; query: string }) =>
  api.post<SearchResult>(`/collections/${encodeURIComponent(collectionId)}/search`, { query })

export const askAssistant = ({
  collectionId,
  messages,
  onProgress,
}: {
  collectionId: string
  messages: ChatIn["messages"]
  onProgress?: (p: ChatProgress) => void
}) => {
  const path = `/collections/${encodeURIComponent(collectionId)}/chat`
  return onProgress
    ? (streamChat(`${path}/stream`, { messages }, onProgress) as Promise<ChatOut>)
    : api.post<ChatOut>(path, { messages })
}
