import { useEffect, useRef } from "react"
import { keepPreviousData, type QueryClient, useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

import {
  acceptCandidate,
  cancelRun,
  candidatesQueryOptions,
  dismissCandidate,
  casesQueryOptions,
  compareQueryOptions,
  estimateQueryOptions,
  evalKeys,
  importCases,
  recordCase,
  runQueryOptions,
  runsQueryOptions,
  saveCases,
  startPair,
  startRun,
  suggestCases,
} from "../api"
import type { EvalCase } from "../types"
import { assistantsKeys } from "@/lib/assistants/api"

export const useEvalCases = (assistantId: string) => useQuery(casesQueryOptions(assistantId))
export const useEvalRuns = (assistantId: string) => useQuery(runsQueryOptions(assistantId))
export const useEvalRun = (assistantId: string, runId: string | null) =>
  useQuery({ ...runQueryOptions(assistantId, runId ?? ""), enabled: !!runId })
/** Aynı koşu ya da eksik taraf sorulmaz. */
export const useEvalComparison = (assistantId: string, baseRun: string | undefined, otherRun: string | undefined) =>
  useQuery({
    ...compareQueryOptions(assistantId, baseRun ?? "", otherRun ?? ""),
    enabled: !!baseRun && !!otherRun && baseRun !== otherRun,
  })

/** Tekrar değişince yenilenir; yenisi gelene kadar önceki tahmin durur. */
export const useEvalEstimate = (assistantId: string, repeats: number, enabled = true) =>
  useQuery({ ...estimateQueryOptions(assistantId, repeats), enabled, placeholderData: keepPreviousData })

/** Etkin koşu bitti: önceki çizimde vardı, şimdi yok (yoklama runsQueryOptions'ta). Biten koşulara dayanan tahmin
 * yenilenir, `onSettled` bir kez çağrılır. */
export function useRunsSettled(assistantId: string, active: boolean, onSettled?: () => void) {
  const queryClient = useQueryClient()
  const wasActive = useRef(active)
  useEffect(() => {
    if (wasActive.current && !active) {
      void queryClient.invalidateQueries({ queryKey: evalKeys.estimates(assistantId) })
      onSettled?.()
    }
    wasActive.current = active
  }, [active, assistantId, onSettled, queryClient])
}

/** Set değişti: yeni set yazılır, soru sayısına bağlı tahmin yenilenir. */
function storeCases(queryClient: QueryClient, assistantId: string, cases: EvalCase[]) {
  queryClient.setQueryData(evalKeys.cases(assistantId), cases)
  void queryClient.invalidateQueries({ queryKey: evalKeys.estimates(assistantId) })
}

export function useUpdateEvalCases(assistantId: string) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: saveCases,
    onSuccess: (cases) => storeCases(queryClient, assistantId, cases),
  })
}

/** Dosyayı okur, KAYDETMEZ: satırlar düzenleyiciye eklenir. */
export const useImportEvalCases = () => useMutation({ mutationFn: importCases })

/** Kayıttan senaryo (ADR-047): öneri düzenleyiciye eklenir, KAYDETMEZ (araç şemaları sunucuda saklanır). */
export const useRecordEvalCase = () => useMutation({ mutationFn: recordCase })

/** Dokümanlardan aday soru üretir, KAYDETMEZ: seçilenler düzenleyiciye eklenir. */
export const useSuggestEvalCases = () => useMutation({ mutationFn: suggestCases })

function useRunsMutation<TVars, TData>(assistantId: string, fn: (vars: TVars) => Promise<TData>) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: fn,
    onSettled: () => queryClient.invalidateQueries({ queryKey: evalKeys.all(assistantId) }),
  })
}

export const useStartEvalRun = (assistantId: string) => useRunsMutation(assistantId, startRun)
export const useStartEvalPair = (assistantId: string) => useRunsMutation(assistantId, startPair)
export const useCancelEvalRun = (assistantId: string) => useRunsMutation(assistantId, cancelRun)

export const useEvalCandidates = (assistantId: string) => useQuery(candidatesQueryOptions(assistantId))

/** Aday kabulü seti değiştirir: set ve aday listesi birlikte tazelenir (asistan istatistiğindeki sayı da). */
export function useAcceptCandidate(assistantId: string) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: acceptCandidate,
    onSuccess: (cases) => storeCases(queryClient, assistantId, cases),
    onSettled: () => {
      void queryClient.invalidateQueries({ queryKey: evalKeys.candidates(assistantId) })
      void queryClient.invalidateQueries({ queryKey: assistantsKeys.usage })
    },
  })
}

export function useDismissCandidate(assistantId: string) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: dismissCandidate,
    onSettled: () => {
      void queryClient.invalidateQueries({ queryKey: evalKeys.candidates(assistantId) })
      void queryClient.invalidateQueries({ queryKey: assistantsKeys.usage })
    },
  })
}
