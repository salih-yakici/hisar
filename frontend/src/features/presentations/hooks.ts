import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

import {
  deleteTemplate,
  presentationKeys,
  removeTemplateLogo,
  setTemplateLogo,
  templatesQueryOptions,
  updateTemplate,
  uploadTemplate,
} from "./api"

export function usePresentationTemplates() {
  return useQuery(templatesQueryOptions)
}

/** Her değişiklik listeyi tazeler (varsayılan değişince öteki satırın rozeti de düşer). */
function useTemplateMutation<V, R>(mutationFn: (vars: V) => Promise<R>) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn,
    onSettled: () => queryClient.invalidateQueries({ queryKey: presentationKeys.templates }),
  })
}

export const useUploadTemplate = () => useTemplateMutation(uploadTemplate)
export const useUpdateTemplate = () => useTemplateMutation(updateTemplate)
export const useDeleteTemplate = () => useTemplateMutation(deleteTemplate)
export const useSetTemplateLogo = () => useTemplateMutation(setTemplateLogo)
export const useRemoveTemplateLogo = () => useTemplateMutation(removeTemplateLogo)
