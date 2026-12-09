import { useCallback } from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

import {
  assistantKeys,
  assistantQueryOptions,
  assistantUsageQueryOptions,
  assistantsQueryOptions,
  catalogQueryOptions,
  chatWithAssistant,
  createAssistant,
  createEmbedPreview,
  deleteAssistant,
  dependenciesQueryOptions,
  dependencyIssuesQueryOptions,
  embedQueryOptions,
  promoteAssistant,
  promoteCheckQueryOptions,
  publishAssistant,
  publishCheckQueryOptions,
  resetAssistantAvatar,
  restoreVersion,
  saveEmbed,
  setAssistantAccess,
  setAssistantAvatar,
  skillsQueryOptions,
  startVoiceSession,
  updateAssistant,
  uploadAssistantAvatar,
  versionQueryOptions,
  applyTemplateUpdate,
  archiveAssistant,
  dismissTemplateUpdate,
  templateUpdateQueryOptions,
  archiveImpactQueryOptions,
  unarchiveAssistant,
  versionsQueryOptions,
} from "../api"
import { voicesListQueryOptions } from "@/lib/voices/api"
import { mcpCatalogQueryOptions, mcpConnectionsQueryOptions } from "@/lib/mcp-connections/api"
import { collectionsListQueryOptions } from "@/lib/collections/api"

export const useCatalog = () => useQuery(catalogQueryOptions)
/** Asistan listesi; `enabled` false iken istenmez (listeyi göremeyen kullanıcı). */
export const useAssistants = (enabled = true) => useQuery({ ...assistantsQueryOptions, enabled })
export const useAssistant = (id: string) => useQuery(assistantQueryOptions(id))
// Sihirbazdaki "yeni sekmede oluştur" bağlantılarından dönünce liste tazelensin (genel ayar: odakta tazeleme kapalı)
export const useCollectionChoices = () => useQuery({ ...collectionsListQueryOptions, refetchOnWindowFocus: true })
export const useSkills = () => useQuery(skillsQueryOptions)
export const useMcpConnections = () => useQuery({ ...mcpConnectionsQueryOptions, refetchOnWindowFocus: true })
export const useMcpCards = () => useQuery(mcpCatalogQueryOptions)

function useInvalidatingMutation<TVars, TData>(fn: (vars: TVars) => Promise<TData>) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: fn,
    onSettled: () => queryClient.invalidateQueries({ queryKey: assistantKeys.all }),
  })
}

export const useCreateAssistant = () => useInvalidatingMutation(createAssistant)
export const useUpdateAssistant = () => useInvalidatingMutation(updateAssistant)
export const useDeleteAssistant = () => useInvalidatingMutation(deleteAssistant)
export const useArchiveAssistant = () => useInvalidatingMutation(archiveAssistant)
export const useUnarchiveAssistant = () => useInvalidatingMutation(unarchiveAssistant)
export const useArchiveImpact = (id: string, enabled: boolean) =>
  useQuery({ ...archiveImpactQueryOptions(id), enabled })
export const useTemplateUpdate = (id: string, enabled: boolean) =>
  useQuery({ ...templateUpdateQueryOptions(id), enabled })
export const useApplyTemplateUpdate = () => useInvalidatingMutation(applyTemplateUpdate)
export const useDismissTemplateUpdate = () => useInvalidatingMutation(dismissTemplateUpdate)
export const useUpdateAssistantAvatar = () => useInvalidatingMutation(setAssistantAvatar)
export const useUpdateAssistantAccess = () => useInvalidatingMutation(setAssistantAccess)
export const useUploadAssistantAvatar = () => useInvalidatingMutation(uploadAssistantAvatar)
export const useResetAssistantAvatar = () => useInvalidatingMutation(resetAssistantAvatar)

/** Test sohbeti: önbelleğe girmez, kaydetmeden taslakla denenebilir (docs/10). */
export const useAssistantChat = () => useMutation({ mutationFn: chatWithAssistant })

/** Sesli dene (SES S6): görüşme bileti. */
export const useVoiceSession = () => useMutation({ mutationFn: startVoiceSession })

export const useEmbed = (assistantId: string, enabled = true) =>
  useQuery({ ...embedQueryOptions(assistantId), enabled })

export function useUpdateEmbed() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: saveEmbed,
    onSuccess: (data, vars) => queryClient.setQueryData(embedQueryOptions(vars.id).queryKey, data),
  })
}

/** Analitik'in asistan görünümü (slug; yerleşikler dahil). */
export const useAssistantUsage = (slug: string | undefined, start: string, end: string) =>
  useQuery({ ...assistantUsageQueryOptions(slug ?? "", start, end), enabled: !!slug })

/** Pencere önizlemesi: her açılışta yeni kısa ömürlü oturum (önbelleğe girmez). */
export const useEmbedPreview = () => useMutation({ mutationFn: createEmbedPreview })

/** Yaşam döngüsü (ADR-043): yayın penceresi, sürüm listesi ve sürüm içeriği; yayın / geri dönüş hepsini tazeler. */
export const useAssistantDependencies = (id: string, enabled = true) =>
  useQuery({ ...dependenciesQueryOptions(id), enabled })
export const useDependencyIssues = (enabled = true) => useQuery({ ...dependencyIssuesQueryOptions, enabled })
export const usePublishCheck = (id: string, enabled = true) => useQuery({ ...publishCheckQueryOptions(id), enabled })
/** Yayın kuralları kutusunu tazeler (Değerlendir adımı: koşu bitince son skor ve kurallar yeniden okunur). */
export function useRefreshPublishCheck(id: string) {
  const queryClient = useQueryClient()
  return useCallback(
    () => void queryClient.invalidateQueries({ queryKey: assistantKeys.publishCheck(id) }),
    [queryClient, id]
  )
}
export const useVersions = (id: string, enabled = true) => useQuery({ ...versionsQueryOptions(id), enabled })
export const useVersion = (id: string, version: number | null) =>
  useQuery({ ...versionQueryOptions(id, version ?? 0), enabled: version !== null })
export const usePublishAssistant = () => useInvalidatingMutation(publishAssistant)
export const usePromoteCheck = (id: string, enabled = true) => useQuery({ ...promoteCheckQueryOptions(id), enabled })
export const usePromoteAssistant = () => useInvalidatingMutation(promoteAssistant)
export const useRestoreVersion = () => useInvalidatingMutation(restoreVersion)

/** Ses kanalının ses listesi (SES S6). */
export const useAssistantVoices = (enabled: boolean) => useQuery({ ...voicesListQueryOptions, enabled })
