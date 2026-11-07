import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

import { addLexiconEntry, deleteLexiconEntry, lexiconQueryOptions, updateLexiconEntry, voiceKeys } from "../api"

export const useLexicon = () => useQuery(lexiconQueryOptions)

function useLexiconMutation<TVars, TData>(fn: (vars: TVars) => Promise<TData>) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: fn,
    onSettled: () => queryClient.invalidateQueries({ queryKey: voiceKeys.lexicon }),
  })
}

export const useAddLexiconEntry = () => useLexiconMutation(addLexiconEntry)
export const useUpdateLexiconEntry = () => useLexiconMutation(updateLexiconEntry)
export const useDeleteLexiconEntry = () => useLexiconMutation(deleteLexiconEntry)
