/** "Sunum hazırla" kartı (SM): seçim `tools` listesine `create_presentation` yazar; kurulumda kapalıysa pasif ve not
 * görünür; Araçlar kutucuklarında ikinci kez çıkmaz. */
import { useEffect } from "react"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { render, screen, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { useForm, useWatch } from "react-hook-form"
import { afterEach, describe, expect, it, vi } from "vitest"

import { StepCapabilities } from "@/features/assistants/components/wizard/step-capabilities"
import type { Form } from "@/features/assistants/components/wizard/wizard-parts"
import type { WizardValues } from "@/features/assistants/schemas"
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

const SWITCH = { name: "Sunum hazırla" }

let latest: string[] = []
function Harness({ tools, installed }: { tools: string[]; installed: boolean }) {
  const base = fromAssistant({
    name: "Satış",
    collection_ids: [],
    definition: { model: "strong", system_prompt: "x", tools, skills: [] },
  } as unknown as Assistant)
  const form = useForm<WizardValues>({ defaultValues: base }) as Form
  const values = useWatch({ control: form.control, name: "tools" })
  useEffect(() => {
    latest = values
  }, [values])
  return <StepCapabilities form={form} presentationsAvailable={installed} />
}

function renderCard({ tools = [], installed = true }: { tools?: string[]; installed?: boolean }) {
  vi.stubGlobal(
    "fetch",
    vi.fn(() => new Promise<Response>(() => {}))
  )
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <QueryClientProvider client={client}>
      <Harness tools={tools} installed={installed} />
    </QueryClientProvider>
  )
  return userEvent.setup()
}

afterEach(() => {
  vi.unstubAllGlobals()
  latest = []
})

describe("sihirbaz › Sunum hazırla kartı (SM)", () => {
  it("seçince tools'a create_presentation girer, şablon notu görünür; kapatınca çıkar", async () => {
    const user = renderCard({ tools: ["search_documents"] })
    const toggle = screen.getByRole("switch", SWITCH)
    expect(toggle).toHaveAccessibleDescription("İstenen sunumu kurum şablonuyla .pptx olarak üretir.")
    await user.click(toggle)
    expect(latest).toEqual(["search_documents", "create_presentation"])
    expect(screen.getByText("Ayarlar › Sunum şablonları")).toBeInTheDocument()
    await user.click(toggle)
    expect(latest).toEqual(["search_documents"])
  })

  it("Araçlar kutucuklarında ikinci kez çıkmaz", async () => {
    const user = renderCard({ tools: ["create_presentation"] })
    await user.click(screen.getByRole("button", { name: /Araçlar/ }))
    const tools = screen.getByRole("group", { name: "Araçlar" })
    expect(within(tools).queryByText("Sunum hazırla")).toBeNull()
  })

  it("kurulumda kapalı: anahtar etkisiz, not görünür; seçili kalmışsa kapatılabilir", async () => {
    renderCard({ installed: false })
    expect(screen.getByRole("switch", SWITCH)).toBeDisabled()
    expect(screen.getByText(/Sunum hazırlama bu kurulumda henüz kapalı/)).toBeInTheDocument()
  })

  it("kurulumda kapalıyken seçili kalmış araç kapatılabilir", async () => {
    const user = renderCard({ tools: ["create_presentation"], installed: false })
    const toggle = screen.getByRole("switch", SWITCH)
    expect(toggle).toBeEnabled()
    await user.click(toggle)
    expect(latest).toEqual([])
  })
})
