import { useEffect } from "react"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { useForm } from "react-hook-form"
import { afterEach, describe, expect, it, vi } from "vitest"

import { StepCapabilities } from "@/features/assistants/components/wizard/step-capabilities"
import type { Form } from "@/features/assistants/components/wizard/wizard-parts"
import { OUTCOME_FIELD_NEW } from "@/features/assistants/schemas"
import { VOICE_OFF, type WizardValues } from "@/features/assistants/schemas"
import type { Assistant } from "@/features/assistants/types"
import { fromAssistant } from "@/features/assistants/wizard-values"

const done = { isPending: false, isError: false, isSuccess: true, data: [] }
vi.mock("@/features/assistants/hooks/use-assistants", () => ({
  useSkills: () => done,
  useMcpConnections: () => done,
  useAssistants: () => done,
  useAssistantVoices: () => done,
}))
vi.mock("@tanstack/react-router", () => ({
  Link: ({ children }: { children: React.ReactNode }) => <a href="/">{children}</a>,
}))

const base = fromAssistant({
  name: "Anket",
  collection_ids: [],
  definition: { model: "strong", system_prompt: "x", tools: [] },
} as unknown as Assistant)

/** Kapalı ama alanlı şema (alan eklenip anahtar kapatılmış); boş alan adı doğrulama hatası taşır. */
function Harness({ voiceOn }: { voiceOn: boolean }) {
  const form = useForm<WizardValues>({
    defaultValues: {
      ...base,
      voice: { ...VOICE_OFF, enabled: voiceOn },
      outcome: { enabled: false, name: "", fields: [{ ...OUTCOME_FIELD_NEW }], when_field: "", when_equals: "" },
    },
  }) as Form
  useEffect(() => {
    form.setError("outcome.fields.0.key", { message: "Alan adı gerekli." })
  }, [form])
  return <StepCapabilities form={form} />
}

async function renderStep(voiceOn: boolean) {
  vi.stubGlobal(
    "fetch",
    vi.fn(() => new Promise(() => {}))
  )
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <QueryClientProvider client={client}>
      <Harness voiceOn={voiceOn} />
    </QueryClientProvider>
  )
  return userEvent.setup()
}

afterEach(() => vi.unstubAllGlobals())

describe("sihirbaz › görüşme sonucu kartı: gizli alanın hatası sessiz kalmaz (GS)", () => {
  it("kapalı ama alanlı şemada satır ve hatası görünür", async () => {
    await renderStep(true)
    expect(screen.getByText(/Kapalı: alanlar saklanır/)).toBeInTheDocument()
    expect(screen.getByRole("textbox", { name: "Alan adı" })).toBeInTheDocument()
    expect(screen.getByText("Alan adı gerekli.")).toBeInTheDocument()
  })

  it("ses kanalı kapalıyken şema hatası kartın yerine uyarıyla görünür", async () => {
    await renderStep(false)
    expect(screen.queryByRole("textbox", { name: "Alan adı" })).not.toBeInTheDocument()
    expect(screen.getByRole("alert")).toHaveTextContent(/ses kanalını aç/)
  })
})
