import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

import {
  collectionKeys,
  collectionsQueryOptions,
  createCollection,
  deleteCollection,
  deleteDocument,
  documentsQueryOptions,
  updateCollection,
  uploadDocument,
} from "../api"

export function useCollections() {
  return useQuery(collectionsQueryOptions)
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
