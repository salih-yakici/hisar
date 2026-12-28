/** Değerlendirme paneli › onRunsSettled (SAS): etkin koşu bitince bir kez çağrılır; etkin koşu yokken çağrılmaz. */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { act, render, screen, waitFor } from "@testing-library/react"
import type { ReactNode } from "react"
import { afterEach, describe, expect, it, vi } from "vitest"

import { evalKeys } from "@/features/evaluations/api"
import { EvalPanel } from "@/features/evaluations/components/eval-panel"
import type { EvalDraft } from "@/features/evaluations/types"
import { stubApi } from "@/test/app-router"

const run = (status: string) => ({
  id: "r1",
  status,
  draft: false,
  total: 2,
  done: status === "done" ? 2 : 0,
  passed: 0,
  partial: 0,
  failed: 0,
  error: null,
  created_at: "2026-12-08T10:00:00Z",
  started_at: null,
  finished_at: null,
  repeats: 1,
  unstable: 0,
  target: "draft",
  version: null,
})

async function renderPanel(statuses: string[], notes?: ReactNode) {
  let call = 0
  stubApi({
    "/assistants/a1/eval/cases": [],
    "/assistants/a1/eval/runs": () => [run(statuses[Math.min(call++, statuses.length - 1)])],
  })
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const settled = vi.fn()
  render(
    <QueryClientProvider client={client}>
      <EvalPanel
        assistantId="a1"
        draft={null}
        form={{} as EvalDraft}
        changes={() => null}
        search={{}}
        onSearch={vi.fn()}
        notes={notes}
        onRunsSettled={settled}
      />
    </QueryClientProvider>
  )
  await screen.findByRole("heading", { name: "Değerlendirme" })
  const refetch = () => act(() => client.refetchQueries({ queryKey: evalKeys.runs("a1"), exact: true }))
  return { client, settled, refetch }
}

afterEach(() => vi.unstubAllGlobals())

describe("değerlendirme paneli › koşu bitince haber (SAS)", () => {
  it("sürüyor → bitti geçişinde bir kez çağrılır", async () => {
    const { settled, refetch } = await renderPanel(["running", "done"])
    expect(settled).not.toHaveBeenCalled()
    await refetch()
    await waitFor(() => expect(settled).toHaveBeenCalledTimes(1))
    await refetch()
    expect(settled).toHaveBeenCalledTimes(1)
  })

  it("koşu kendiliğinden bitince yan yana kurmanın tahmini tazelenir (IAK)", async () => {
    const { client, refetch } = await renderPanel(["running", "running", "done"])
    const key = evalKeys.estimate("a1", 3)
    client.setQueryData(key, { questions: 2, duration_ms: null, tokens: null, runs_left: 8 })
    await refetch()
    expect(client.getQueryState(key)?.isInvalidated).toBe(false)
    await refetch()
    await waitFor(() => expect(client.getQueryState(key)?.isInvalidated).toBe(true))
  })

  it("etkin koşu yokken çağrılmaz", async () => {
    const { settled, refetch } = await renderPanel(["done"])
    await refetch()
    await refetch()
    expect(settled).not.toHaveBeenCalled()
  })
})

describe("değerlendirme paneli › başlatmadan önceki uyarılar (DAK)", () => {
  it("başlat düğmesinin altında görünür; koşu sürerken görünmez", async () => {
    const { refetch } = await renderPanel(["done", "running"], <p>uyarı</p>)
    expect(screen.getByRole("button", { name: "Değerlendirmeyi başlat" })).toBeInTheDocument()
    expect(screen.getByText("uyarı")).toBeInTheDocument()
    await refetch()
    expect(await screen.findByRole("button", { name: "Durdur" })).toBeInTheDocument()
    expect(screen.queryByText("uyarı")).toBeNull()
  })
})
