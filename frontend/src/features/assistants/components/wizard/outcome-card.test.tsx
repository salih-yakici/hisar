import { useEffect } from "react"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { act, render, renderHook, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { useForm } from "react-hook-form"
import { afterEach, describe, expect, it, vi } from "vitest"

import { StepCapabilities } from "@/features/assistants/components/wizard/step-capabilities"
import type { Form } from "@/features/assistants/components/wizard/wizard-parts"
import { OUTCOME_FIELD_NEW } from "@/features/assistants/schemas"
import { VOICE_OFF, type WizardValues } from "@/features/assistants/schemas"
import type { Assistant } from "@/features/assistants/types"
import { FIELD_NAMES, fromAssistant } from "@/features/assistants/wizard-values"
import { ApiError } from "@/lib/api-error"
import { errorMessage } from "@/lib/errors"
import { applyServerError } from "@/lib/form-errors"
import { TENANT_LIMITS_DEFAULT } from "@/lib/tenant-limits/defaults"

const done = { isPending: false, isError: false, isSuccess: true, data: [] }
vi.mock("@/features/assistants/hooks/use-assistants", () => ({
  useSkills: () => done,
  useMcpConnections: () => done,
  useAssistants: () => done,
  useAssistantVoices: () => done,
}))
let analysis = 1
vi.mock("@/lib/tenant-limits/hooks", () => ({
  useTenantLimits: () => ({ ...TENANT_LIMITS_DEFAULT, voice_call_analysis: analysis }),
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

afterEach(() => {
  vi.unstubAllGlobals()
  analysis = 1
})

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

describe("sihirbaz › görüşme sonucu kartı: kurum ve sunucu (GS, K3, K16)", () => {
  it("kurumda görüşme analizi kapalıysa uyarı görünür, açıksa görünmez", async () => {
    analysis = 0
    const { unmount } = render(
      <QueryClientProvider client={new QueryClient()}>
        <Harness voiceOn />
      </QueryClientProvider>
    )
    expect(screen.getByRole("status")).toHaveTextContent(/Kurumda görüşme analizi kapalı/)
    unmount()
    analysis = 1
    await renderStep(true)
    expect(screen.queryByText(/Kurumda görüşme analizi kapalı/)).not.toBeInTheDocument()
  })

  it("sonuç şemasının sunucu 422'si sihirbazın eşlemesiyle formun altına (root) düşer", () => {
    const { result } = renderHook(() => useForm<WizardValues>())
    void result.current.formState.errors // react-hook-form hata durumuna abone olunur (formState vekili)
    const error = new ApiError(422, "validation_error", "istek-1", [
      { field: "definition.outcome", issue: "kayıt koşulu var olmayan alana bağlı" },
    ])
    act(() =>
      applyServerError(
        result.current,
        error,
        { tool_limit_reached: "tools", assistant_limit_reached: "name" }, // assistant-wizard.tsx ile aynı eşleme
        FIELD_NAMES
      )
    )
    expect(result.current.formState.errors.root?.message).toBe(errorMessage(error))
    expect(result.current.formState.errors.outcome).toBeUndefined()
  })
})
