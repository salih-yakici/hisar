import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

import {
  askAssistant,
  collectionKeys,
  collectionsQueryOptions,
  createCollection,
  deleteCollection,
  deleteDocument,
  documentContentQueryOptions,
  documentsQueryOptions,
  searchCollection,
  updateCollection,
  uploadDocument,
} from "../api"

/** Arama denemesi önbelleğe girmez: her sorgu yeni çağrı, sonuç yalnızca panelde yaşar. */
export function useSearchCollection() {
  return useMutation({ mutationFn: searchCollection })
}

/** Asistana sor: sohbet yalnızca panelde yaşar, önbelleğe girmez. */
export function useAskAssistant() {
  return useMutation({ mutationFn: askAssistant })
}

export function useCollections() {
  return useQuery(collectionsQueryOptions)
}

export function useDocumentContent(documentId: string, version: number, enabled: boolean) {
  return useQuery({ ...documentContentQueryOptions(documentId, version), enabled })
}

export function useDocuments(collectionId: string) {
  return useQuery(documentsQueryOptions(collectionId))
}

function useInvalidatingMutation<TVars, TData>(fn: (vars: TVars) => Promise<TData>) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: fn,
    // Sayılar (doküman, boyut) koleksiyon listesinde de değişir
    onSettled: () => queryClient.invalidateQueries({ queryKey: collectionKeys.all }),
  })
}

export const useCreateCollection = () => useInvalidatingMutation(createCollection)
export const useUpdateCollection = () => useInvalidatingMutation(updateCollection)
export const useDeleteCollection = () => useInvalidatingMutation(deleteCollection)
export const useUploadDocument = () => useInvalidatingMutation(uploadDocument)
export const useDeleteDocument = () => useInvalidatingMutation(deleteDocument)
