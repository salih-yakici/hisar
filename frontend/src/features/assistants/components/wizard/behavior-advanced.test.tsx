/** Davranış › Gelişmiş başlığının örnekleme sayacı (SAS; sampling-card.test.tsx'ten aynı girdi ve beklentiyle taşındı). */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { render, screen } from "@testing-library/react"
import { useForm } from "react-hook-form"
import { afterEach, describe, expect, it, vi } from "vitest"

import { useAdvancedStatus } from "@/features/assistants/components/wizard/behavior-advanced"
import type { Form } from "@/features/assistants/components/wizard/wizard-parts"
import type { WizardValues } from "@/features/assistants/schemas"
import { fromAssistant } from "@/features/assistants/wizard-values"
import { stubApi } from "@/test/app-router"

const topK = { name: "top_k", integer: true, low: 1, high: 100, default: 20 }
const topP = { name: "top_p", integer: false, low: 0.05, high: 1, default: 0.8, step: 0.05 }
const MODELS = [{ role: "strong", name: "hisar-qwen3.8-27b", context: 65536, sampling: [topK, topP] }]

function Status({ sampling }: { sampling: WizardValues["sampling"] }) {
  const base = fromAssistant({
    name: "İK",
    collection_ids: [],
    definition: { model: "strong", system_prompt: "x", tools: [] },
  } as never)
  const form = useForm<WizardValues>({ defaultValues: { ...base, sampling } }) as Form
  return <p>{useAdvancedStatus(form)}</p>
}

afterEach(() => vi.unstubAllGlobals())

describe("Davranış › Gelişmiş başlığı (SAS)", () => {
  it("sayaç yalnızca modele gidecek değeri sayar (aralık dışı sayılmaz)", async () => {
    stubApi({ "/models": MODELS })
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    render(
      <QueryClientProvider client={client}>
        <Status sampling={{ top_k: 500, top_p: 0.9 }} />
      </QueryClientProvider>
    )
    expect(await screen.findByText(/· 1 örnekleme ayarı$/)).toBeInTheDocument()
  })
})
