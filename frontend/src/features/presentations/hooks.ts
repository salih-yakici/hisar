import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

import { tenantMeKeys, tenantQueryOptions } from "@/lib/tenant-limits/api"
import {
  deleteTemplate,
  presentationKeys,
  removeTemplateLogo,
  setPresentationsAllowed,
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

/** Kurum bilgisi (`/tenants/me`): sunum anahtarının değeri `limits.presentations_allowed` (1 / 0). */
export const useTenantMe = () => useQuery(tenantQueryOptions)

/** Kurumun sunum anahtarı; kaydedince `/tenants/me` yenilenir (sihirbaz kartı ve genel sohbet notu aynı değeri okur). */
export function useSetPresentationsAllowed() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: setPresentationsAllowed,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: tenantMeKeys.me }),
  })
}
