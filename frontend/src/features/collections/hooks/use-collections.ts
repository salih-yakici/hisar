import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

import {
  archiveCollection,
  collectionImpactQueryOptions,
  collectionKeys,
  createCollection,
  deleteCollection,
  deleteDocument,
  documentContentQueryOptions,
  documentsQueryOptions,
  purgeDocument,
  restoreDocument,
  searchCollection,
  trashQueryOptions,
  unarchiveCollection,
  updateCollection,
  uploadDocument,
} from "../api"
import { collectionsListQueryOptions } from "@/lib/collections/api"

/** Arama denemesi önbelleğe girmez: her sorgu yeni çağrı, sonuç yalnızca panelde yaşar. */
export function useSearchCollection() {
  return useMutation({ mutationFn: searchCollection })
}

export function useCollections() {
  return useQuery(collectionsListQueryOptions)
}

export function useDocumentContent(documentId: string, version: number, enabled: boolean) {
  return useQuery({ ...documentContentQueryOptions(documentId, version), enabled })
}

/** Doküman listesi görür ve üstüne (YT3); kullananda istenmez. */
export function useDocuments(collectionId: string, enabled = true) {
  return useQuery({ ...documentsQueryOptions(collectionId), enabled })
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

export const useArchiveCollection = () => useInvalidatingMutation(archiveCollection)
export const useUnarchiveCollection = () => useInvalidatingMutation(unarchiveCollection)
export const useRestoreDocument = () => useInvalidatingMutation(restoreDocument)
export const usePurgeDocument = () => useInvalidatingMutation(purgeDocument)

/** Etki yalnızca pencere açılınca istenir (her açılışta güncel). */
export function useCollectionImpact(id: string, enabled: boolean) {
  return useQuery({ ...collectionImpactQueryOptions(id), enabled })
}

/** Silinenler sekmesi açılınca (görür ve üstü). */
export function useTrash(id: string, enabled: boolean) {
  return useQuery({ ...trashQueryOptions(id), enabled })
}
