import { useEffect } from "react"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { render, screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { useForm, useWatch } from "react-hook-form"
import { afterEach, describe, expect, it, vi } from "vitest"

import { StepKnowledge } from "@/features/assistants/components/wizard/step-basics"
import type { Form } from "@/features/assistants/components/wizard/wizard-parts"
import type { WizardValues } from "@/features/assistants/schemas"
import type { Assistant, Definition } from "@/features/assistants/types"
import { definitionOf, fromAssistant } from "@/features/assistants/wizard-values"

const done = { isPending: false, isError: false, isSuccess: true, data: [] }
vi.mock("@/features/assistants/hooks/use-assistants", () => ({
  useSkills: () => done,
  useMcpConnections: () => done,
  useAssistants: () => done,
  useAssistantVoices: () => done,
}))
// Bilgi tabanı adımı (ATA K1): koleksiyon listesi boş döner
vi.mock("@/lib/collections/hooks", () => ({ useCollectionChoices: () => done }))
// Kartlardaki bağlantılar (Koruma, Bağlantılar) rota ağacı istemesin
vi.mock("@tanstack/react-router", () => ({
  Link: ({ children }: { children: React.ReactNode }) => <a href="/">{children}</a>,
}))

/** Arama kipi eklenmeden önce kaydedilmiş taslak: tanımda `retrieval_mode` anahtarı yok. */
function oldDraft(tools: string[]): Assistant {
  const definition = {
    api_write: "off",
    assistant_memory: false,
    browser: false,
    browser_read_only: false,
    code_exec: false,
    code_network: false,
    max_tool_calls: 8,
    mcp_write: false,
    model: "strong",
    output_format: "markdown",
    plan_approval: false,
    stream: true,
    subtasks: false,
    system_prompt: "Kısa cevap ver.",
    task_memory: false,
    temperature: 0.2,
    tools,
    user_memory: false,
  } as Omit<Definition, "retrieval_mode"> as Definition
  return { name: "İK", collection_ids: [], definition } as unknown as Assistant
}

let latest: WizardValues | undefined
function Harness({ tools }: { tools: string[] }) {
  const form = useForm<WizardValues>({ defaultValues: fromAssistant(oldDraft(tools)) }) as Form
  const values = useWatch({ control: form.control }) as WizardValues
  useEffect(() => {
    latest = values
  }, [values])
  return <StepKnowledge form={form} />
}

async function renderStep(tools: string[]) {
  // Kurum kısıtları yüklenmeden önerilen varsayılanla çizilir: istek hiç dönmez
  vi.stubGlobal(
    "fetch",
    vi.fn(() => new Promise(() => {}))
  )
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <QueryClientProvider client={client}>
      <Harness tools={tools} />
    </QueryClientProvider>
  )
  return userEvent.setup()
}

afterEach(() => {
  vi.unstubAllGlobals()
  latest = undefined
})

describe("sihirbaz › arama kipi kartı (RM)", () => {
  it("yalnızca Doküman araması seçiliyken görünür", async () => {
    const user = await renderStep([])
    expect(screen.queryByRole("radiogroup", { name: "Arama kipi" })).not.toBeInTheDocument()
    await user.click(screen.getByRole("checkbox", { name: /Dokümanlarda ara/ }))
    expect(screen.getByRole("radiogroup", { name: "Arama kipi" })).toBeInTheDocument()
    await user.click(screen.getByRole("checkbox", { name: /Dokümanlarda ara/ }))
    expect(screen.queryByRole("radiogroup", { name: "Arama kipi" })).not.toBeInTheDocument()
  })

  it("eski taslak (alan yok) varsayılanla (always) açılır; Önerilen rozeti auto'da, yeni asistanın auto ile başladığı yazar", async () => {
    await renderStep(["search_documents"])
    const always = screen.getByRole("radio", { name: /Her soruda ara/ })
    expect(always).toBeChecked()
    expect(always.closest("label")).not.toHaveTextContent("Önerilen")
    const auto = screen.getByRole("radio", { name: /Model karar versin/ })
    expect(auto).not.toBeChecked()
    expect(auto.closest("label")).toHaveTextContent("Önerilen")
    const routed = screen.getByRole("radio", { name: /Gerektiğinde ara/ })
    expect(routed).not.toBeChecked()
    expect(routed.closest("label")).not.toHaveTextContent("Önerilen")
    expect(screen.getByRole("radiogroup", { name: "Arama kipi" })).toHaveAccessibleDescription(
      /Yeni asistan “Model karar versin” ile başlar\. Küçük modelde “Her soruda ara” daha güvenlidir\./
    )
    expect(latest?.retrieval_mode).toBe("always")
  })

  it("klavyeyle seçim: ok tuşları kipi değiştirir; seçim forma ve gövdeye gider", async () => {
    const user = await renderStep(["search_documents"])
    // Radix odağı bir sonraki tikte taşır ve basılı ok tuşuyla seçer (tarayıcıdaki gibi: bas, bekle, bırak)
    const press = async (key: string, name: RegExp) => {
      await user.keyboard(`{${key}>}`)
      await waitFor(() => expect(screen.getByRole("radio", { name })).toBeChecked())
      await user.keyboard(`{/${key}}`)
      expect(screen.getByRole("radio", { name })).toHaveFocus()
    }
    screen.getByRole("radio", { name: /Gerektiğinde ara/ }).focus()
    await press("ArrowDown", /Model karar versin/)
    expect(latest?.retrieval_mode).toBe("auto")
    await press("ArrowDown", /Her soruda ara/)
    expect(latest?.retrieval_mode).toBe("always")
    expect(latest && definitionOf(latest, null).retrieval_mode).toBe("always")
    await press("ArrowUp", /Model karar versin/)
    expect(latest?.retrieval_mode).toBe("auto")
  })

  it("Tab sırası: doküman aracından sonra seçili kip gelir", async () => {
    const user = await renderStep(["search_documents"])
    await user.click(screen.getByRole("radio", { name: /Her soruda ara/ }))
    screen.getByRole("checkbox", { name: /Dokümanı baştan sona oku/ }).focus()
    await user.tab()
    expect(screen.getByRole("radio", { name: /Her soruda ara/ })).toHaveFocus()
  })
})
