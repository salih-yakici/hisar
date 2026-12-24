import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

import type { ReasoningEffort } from "@/lib/models/reasoning"
import { chatPreferencesQueryOptions, saveChatPreferences } from "../api"

/**
 * Kişinin genel sohbetteki düşünme seçimi (GDS); `null` = kurumun seçimi. `enabled`: modelin yeteneği yoksa istek atılmaz.
 * Kaydedilirken yeni seçim görünür (`choice`); kaydedilemezse sunucudaki eski seçim kendiliğinden geri gelir.
 */
export function useReasoningPreference(enabled: boolean) {
  const queryClient = useQueryClient()
  const { queryKey } = chatPreferencesQueryOptions
  const saved = useQuery({ ...chatPreferencesQueryOptions, enabled })
  const save = useMutation({
    mutationFn: (reasoning_effort: ReasoningEffort | null) => saveChatPreferences({ reasoning_effort }),
    // Art arda seçimler sırayla gider: sunucuda ve ekranda son seçim kalır
    scope: { id: "chat-preferences" },
    onSuccess: async (data) => {
      await queryClient.cancelQueries({ queryKey }) // kayıttan önce başlamış okuma yeni seçimi ezmesin
      queryClient.setQueryData(queryKey, data)
    },
  })
  return { saved, save, choice: save.isPending ? save.variables : saved.data?.reasoning_effort }
}
