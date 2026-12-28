/** Soru seti değişince yan yana kurmanın tahmini (soru sayısına bağlı) tazelenir (IAK). */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { act, renderHook, waitFor } from "@testing-library/react"
import type { ReactNode } from "react"
import { afterEach, expect, it, vi } from "vitest"

import { stubApi } from "@/test/app-router"
import { evalKeys } from "../api"
import type { EvalCase } from "../types"
import { useAcceptCandidate, useUpdateEvalCases } from "./use-evaluations"

const evalCase = { question: "Soru?", expected: "", must_include: [], refuse: true } as unknown as EvalCase

afterEach(() => vi.unstubAllGlobals())

const setup = () => {
  stubApi({ "/assistants/a1/eval/cases": [], "/assistants/a1/eval/candidates/c1/accept": [] })
  const client = new QueryClient()
  const key = evalKeys.estimate("a1", 3)
  client.setQueryData(key, { questions: 2, duration_ms: null, tokens: null, runs_left: 8 })
  const wrapper = ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={client}>{children}</QueryClientProvider>
  )
  return { wrapper, invalidated: () => client.getQueryState(key)?.isInvalidated }
}

it("soru seti kaydedilince", async () => {
  const { wrapper, invalidated } = setup()
  const { result } = renderHook(() => useUpdateEvalCases("a1"), { wrapper })
  act(() => result.current.mutate({ assistantId: "a1", cases: [] }))
  await waitFor(() => expect(result.current.isSuccess).toBe(true))
  expect(invalidated()).toBe(true)
})

it("aday sete eklenince", async () => {
  const { wrapper, invalidated } = setup()
  const { result } = renderHook(() => useAcceptCandidate("a1"), { wrapper })
  act(() => result.current.mutate({ assistantId: "a1", candidateId: "c1", evalCase }))
  await waitFor(() => expect(result.current.isSuccess).toBe(true))
  expect(invalidated()).toBe(true)
})
