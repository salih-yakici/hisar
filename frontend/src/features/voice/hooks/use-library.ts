import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

import {
  actOnVoice,
  apiKeyNamesQueryOptions,
  createDesignedVoice,
  createVoice,
  designCandidates,
  deleteVoice,
  inviteVoiceOwner,
  previewVoice,
  setVoiceAccess,
  updateVoice,
  voiceKeys,
  voiceUsageQueryOptions,
} from "../api"
import type { VoiceProfile } from "../types"
import { POLL } from "@/lib/query-timing"
import { voiceLibraryQueryOptions } from "@/lib/voices/api"

/** Rıza ya da onay bekleyen ses varken liste 10 sn'de bir yenilenir (ses sahibi kendi cihazında ilerler). */
export const useLibrary = () =>
  useQuery({
    ...voiceLibraryQueryOptions,
    refetchInterval: (query) =>
      (query.state.data as VoiceProfile[] | undefined)?.some((v) => v.status === "consent_pending") ? POLL.slow : false,
  })

function useLibraryMutation<TVars, TData>(fn: (vars: TVars) => Promise<TData>) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: fn,
    onSettled: () => {
      void queryClient.invalidateQueries({ queryKey: voiceKeys.library })
      void queryClient.invalidateQueries({ queryKey: voiceKeys.voices }) // stüdyonun ses listesi
    },
  })
}

export const useCreateVoice = () => useLibraryMutation(createVoice)
export const useUpdateVoice = () => useLibraryMutation(updateVoice)
export const useInviteVoiceOwner = () => useLibraryMutation(inviteVoiceOwner)
export const useVoiceAction = () => useLibraryMutation(actOnVoice)
export const useDeleteVoice = () => useLibraryMutation(deleteVoice)
export const useUpdateVoiceAccess = () => useLibraryMutation(setVoiceAccess)
export const useApiKeyNames = () => useQuery(apiKeyNamesQueryOptions)
/** Onaydan önce dinle (onay bekleyen ses yalnızca portalda, yöneticiye). */
export const usePreviewVoice = () => useMutation({ mutationFn: previewVoice })
/** Kullanım geçmişi yalnızca açılınca istenir. */
export const useVoiceUsage = (id: string, enabled: boolean) => useQuery({ ...voiceUsageQueryOptions(id), enabled })
export const useDesignCandidates = () => useMutation({ mutationFn: designCandidates })
export const useCreateDesignedVoice = () => useLibraryMutation(createDesignedVoice)
