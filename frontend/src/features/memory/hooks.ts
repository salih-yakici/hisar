import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

import {
  editNote,
  forgetAll,
  forgetNote,
  memoryQueryOptions,
  memorySettingsQueryOptions,
  saveMemorySettings,
} from "./api"
import { memoryKeys } from "./api"

export const useMemory = (assistantId: string | null) => useQuery(memoryQueryOptions(assistantId))
export const useMemorySettings = () => useQuery(memorySettingsQueryOptions)

function useMemoryMutation<V, R>(fn: (v: V) => Promise<R>) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: fn,
    onSuccess: () => client.invalidateQueries({ queryKey: memoryKeys.all }),
  })
}

export const useEditNote = () => useMemoryMutation(editNote)
export const useForgetNote = () => useMemoryMutation(forgetNote)
export const useForgetAll = () => useMemoryMutation(forgetAll)
export const useUpdateMemorySettings = () => useMemoryMutation(saveMemorySettings)
