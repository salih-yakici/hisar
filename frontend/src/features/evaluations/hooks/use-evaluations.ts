import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

import {
  cancelRun,
  casesQueryOptions,
  evalKeys,
  importCases,
  runQueryOptions,
  runsQueryOptions,
  saveCases,
  startRun,
  suggestCases,
} from "../api"

export const useEvalCases = (assistantId: string) => useQuery(casesQueryOptions(assistantId))
export const useEvalRuns = (assistantId: string) => useQuery(runsQueryOptions(assistantId))
export const useEvalRun = (assistantId: string, runId: string | null) =>
  useQuery({ ...runQueryOptions(assistantId, runId ?? ""), enabled: !!runId })

export function useSaveEvalCases(assistantId: string) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: saveCases,
    onSuccess: (cases) => queryClient.setQueryData(evalKeys.cases(assistantId), cases),
  })
}

/** Dosyayı okur, KAYDETMEZ: satırlar düzenleyiciye eklenir. */
export const useImportEvalCases = () => useMutation({ mutationFn: importCases })

/** Dokümanlardan aday soru üretir, KAYDETMEZ: seçilenler düzenleyiciye eklenir. */
export const useSuggestEvalCases = () => useMutation({ mutationFn: suggestCases })

function useRunsMutation<TVars, TData>(assistantId: string, fn: (vars: TVars) => Promise<TData>) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: fn,
    onSettled: () => queryClient.invalidateQueries({ queryKey: ["evals", assistantId] }),
  })
}

export const useStartEvalRun = (assistantId: string) => useRunsMutation(assistantId, startRun)
export const useCancelEvalRun = (assistantId: string) => useRunsMutation(assistantId, cancelRun)
