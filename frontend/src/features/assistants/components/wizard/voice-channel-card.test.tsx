/** Sihirbazın ses kanalı kartı › ses (GSS Kabul 4): "Varsayılan" (örneksiz) listede yok, yeni kanalda Duru seçili;
 * kayıt defteri kapalı kurulumda tek seçenek Duru ve "ses modelleri kapalı" notu. */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { render, screen } from "@testing-library/react"
import { useForm } from "react-hook-form"
import { afterEach, describe, expect, it, vi } from "vitest"

import { VoiceChannelCard } from "@/features/assistants/components/wizard/voice-channel-card"
import type { Form } from "@/features/assistants/components/wizard/wizard-parts"
import type { WizardValues } from "@/features/assistants/schemas"
import { newAssistantValues } from "@/features/assistants/wizard-values"

const voice = (id: string, name: string, kind: "preset" | "clone" = "preset") => ({
  id,
  name,
  description: "",
  kind,
  language: "tr",
  tags: [],
})
let voices: unknown[] = []
vi.mock("@/features/assistants/hooks/use-assistants", () => ({
  useAssistantVoices: () => ({ isPending: false, isError: false, isSuccess: true, data: voices }),
}))

function Harness() {
  const base = newAssistantValues()
  const form = useForm<WizardValues>({
    defaultValues: { ...base, voice: { ...base.voice, enabled: true } },
  }) as Form
  return <VoiceChannelCard form={form} />
}

function renderCard() {
  vi.stubGlobal(
    "fetch",
    vi.fn(() => new Promise(() => {}))
  )
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <QueryClientProvider client={client}>
      <Harness />
    </QueryClientProvider>
  )
}

afterEach(() => {
  vi.unstubAllGlobals()
  voices = []
})

describe("Ses kanalı › ses", () => {
  it("Varsayılan listede yok, Duru seçili; kurum sesi adıyla", () => {
    voices = [
      voice("default", "Varsayılan"),
      voice("duru", "Duru"),
      voice("ebru", "Ebru"),
      voice("v1", "Anons", "clone"),
    ]
    renderCard()
    const select = screen.getByRole("combobox", { name: "Ses" })
    expect(select).toHaveValue("duru")
    const options = screen.getAllByRole("option").map((o) => o.textContent)
    expect(options).toEqual(["Duru", "Ebru", "Anons (kurum sesi)"])
    expect(screen.queryByText(/Ses modelleri bu kurulumda kapalı/)).toBeNull()
  })

  it("ses modelleri kapalı (liste yalnız örneksiz ses): tek seçenek Duru ve not", () => {
    voices = [voice("default", "Varsayılan")]
    renderCard()
    expect(screen.getAllByRole("option").map((o) => o.textContent)).toEqual(["Duru"])
    expect(screen.getByRole("combobox", { name: "Ses" })).toHaveValue("duru")
    expect(screen.getByText(/Ses modelleri bu kurulumda kapalı/)).toBeInTheDocument()
  })
})
