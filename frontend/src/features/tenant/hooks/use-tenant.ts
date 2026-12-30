import { isPendingApproval } from "@/lib/change-request"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

import {
  agentSettingsQueryOptions,
  generalAssistantCollectionsQueryOptions,
  generalAssistantQueryOptions,
  publishRulesQueryOptions,
  questionInsightsQueryOptions,
  resetToolLimit,
  resetWaitPhrase,
  runDetailQueryOptions,
  saveRunDetail,
  saveToolLimit,
  saveWaitPhrase,
  saveAgentSettings,
  saveGeneralAssistant,
  saveGeneralAssistantCollections,
  savePublishRules,
  saveSso,
  saveTimezone,
  setImageInputAllowed,
  setQuestionInsights,
  setSsoEnabled,
  setUpGeneralAssistant,
  ssoQueryOptions,
  submitSso,
  tenantQueryOptions,
  toolLimitsQueryOptions,
  verifySsoDomain,
  waitPhrasesQueryOptions,
  withdrawSso,
  tenantKeys,
} from "../api"
import type { GeneralAssistant, Sso } from "../types"
import { assistantsKeys } from "@/lib/assistants/api"
import { changeRequestKeys } from "@/lib/change-request"
import { tenantMeKeys } from "@/lib/tenant-limits/api"
import { ApiError } from "@/lib/api-error"
import { POLL } from "@/lib/query-timing"

export function useTenant() {
  return useQuery(tenantQueryOptions)
}

/** Saat dilimi değişince kurum bilgisi tazelenir (görev formu dilimi oradan okur). */
export function useUpdateTimezone() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: saveTimezone,
    onSettled: () => queryClient.invalidateQueries({ queryKey: tenantQueryOptions.queryKey }),
  })
}

/** Sohbette resim anahtarı (GR); kaydedince kurum bilgisi tazelenir (sohbetin ek düğmesi aynı değeri okur). */
export function useSetImageInputAllowed() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: setImageInputAllowed,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: tenantQueryOptions.queryKey }),
  })
}

export function useQuestionInsights(enabled = true) {
  return useQuery({ ...questionInsightsQueryOptions, enabled })
}

/** Açıp kapatınca kurum bilgisi (sohbet notu) ve asistan detayları da tazelenir. */
export function useUpdateQuestionInsights() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: setQuestionInsights,
    onSettled: () => {
      void queryClient.invalidateQueries({ queryKey: tenantKeys.all })
      void queryClient.invalidateQueries({ queryKey: assistantsKeys.all })
    },
  })
}

export function useRunDetailSettings() {
  return useQuery(runDetailQueryOptions)
}

/** Kaydedince kurum bilgisi (sohbet notu, geçmiş paneli) de tazelenir. */
export function useSaveRunDetail() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: saveRunDetail,
    onSuccess: (data) => {
      queryClient.setQueryData(runDetailQueryOptions.queryKey, data)
      void queryClient.invalidateQueries({ queryKey: tenantQueryOptions.queryKey })
    },
  })
}

export function useGeneralAssistant() {
  return useQuery(generalAssistantQueryOptions)
}

/** Kaydedince kurum bilgisi (Sohbet ekranındaki seçenek) de tazelenir. */
export function useUpdateGeneralAssistant() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: saveGeneralAssistant,
    onSuccess: (data) => queryClient.setQueryData(generalAssistantQueryOptions.queryKey, data),
    onSettled: () => void queryClient.invalidateQueries({ queryKey: tenantMeKeys.me }),
  })
}

/** Kurulum durumu, bekleyen üyenin ekranı için yoklanarak (IKK): yönetici bitirince ekran kendiliğinden geçer. */
export function useSetupState() {
  return useQuery({ ...tenantQueryOptions, refetchInterval: POLL.running, select: (tenant) => tenant.setup_state })
}

/** İlk kurulumu bitirir (IKK). Durum önbelleğe hemen yazılır (başkası bitirmişse, 409, o da): portalın kilidi bu değeri
 * okur, tazeleme gecikse de kurulum ekranına geri dönülmez. */
export function useSetUpGeneralAssistant() {
  const queryClient = useQueryClient()
  const finished = (saved?: GeneralAssistant) => {
    if (saved) queryClient.setQueryData(generalAssistantQueryOptions.queryKey, saved)
    queryClient.setQueryData(
      tenantQueryOptions.queryKey,
      (tenant) =>
        tenant && {
          ...tenant,
          setup_state: "done" as const,
          ...(saved && { general_assistant_name: saved.name, general_assistant_avatar: saved.avatar }),
        }
    )
    void queryClient.invalidateQueries({ queryKey: tenantKeys.all })
  }
  return useMutation({
    mutationFn: setUpGeneralAssistant,
    onSuccess: finished,
    onError: (error) => {
      if (error instanceof ApiError && error.code === "general_setup_done") finished()
    },
  })
}

/** Genel sohbete bağlı koleksiyonlar; `enabled` yalnızca `studio.assistants.manage` izni olana (izinsize 403). */
export function useGeneralAssistantCollections(enabled = true) {
  return useQuery({ ...generalAssistantCollectionsQueryOptions, enabled })
}

export function useUpdateGeneralAssistantCollections() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: saveGeneralAssistantCollections,
    onSuccess: (data) => queryClient.setQueryData(generalAssistantCollectionsQueryOptions.queryKey, data),
  })
}

export function useAgentSettings() {
  return useQuery(agentSettingsQueryOptions)
}

export function useUpdateAgentSettings() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: saveAgentSettings,
    onSuccess: (data) => queryClient.setQueryData(agentSettingsQueryOptions.queryKey, data),
  })
}

export function useSso(enabled = true) {
  return useQuery({ ...ssoQueryOptions, enabled })
}

/** SSO işlemleri yanıtta güncel durumu döner: önbelleğe doğrudan yazılır (geri çekmede yeniden okunur). */
function useSsoMutation<TVars>(fn: (vars: TVars) => Promise<Sso | void>) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: fn,
    onSuccess: (data) => {
      if (data) queryClient.setQueryData(ssoQueryOptions.queryKey, data)
      else void queryClient.invalidateQueries({ queryKey: ssoQueryOptions.queryKey })
    },
  })
}

export const useUpdateSso = () => useSsoMutation(saveSso)
export const useVerifySsoDomain = () => useSsoMutation(verifySsoDomain)
export const useSubmitSso = () => useSsoMutation(submitSso)
export const useUpdateSsoEnabled = () => useSsoMutation(setSsoEnabled)
export const useWithdrawSso = () => useSsoMutation(withdrawSso)

export function usePublishRules() {
  return useQuery(publishRulesQueryOptions)
}

export function useUpdatePublishRules() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: savePublishRules,
    onSuccess: (data) => {
      if (!isPendingApproval(data)) queryClient.setQueryData(publishRulesQueryOptions.queryKey, data)
      else void queryClient.invalidateQueries({ queryKey: changeRequestKeys.all })
    },
  })
}

export function useWaitPhrases() {
  return useQuery(waitPhrasesQueryOptions)
}

function useWaitPhraseMutation<V>(fn: (vars: V) => Promise<unknown>) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: fn,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: waitPhrasesQueryOptions.queryKey }),
  })
}

export const useUpdateWaitPhrase = () => useWaitPhraseMutation(saveWaitPhrase)
export const useResetWaitPhrase = () => useWaitPhraseMutation(resetWaitPhrase)

export function useToolLimits() {
  return useQuery(toolLimitsQueryOptions)
}

/** Hata da tazeler: iki sınır birbirine bağlı, ret başkasının arada değiştirdiği değerden gelebilir. */
function useToolLimitMutation<V>(fn: (vars: V) => Promise<void>) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: fn,
    onSettled: () => queryClient.invalidateQueries({ queryKey: toolLimitsQueryOptions.queryKey }),
  })
}

export const useUpdateToolLimit = () => useToolLimitMutation(saveToolLimit)
export const useResetToolLimit = () => useToolLimitMutation(resetToolLimit)
