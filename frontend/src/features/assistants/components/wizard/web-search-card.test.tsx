/** "İnternette ara" satırı (WA, ATA): seçim `tools` listesine `web_search` yazar; kurulum ya da kurum kapalıysa not
 * gösterir (kapalıyken de seçilebilir), seçiliyken yurt dışı aktarım notu görünür. Araçlar'da bir kez çıkar. */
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

const SWITCH = { name: "İnternette ara" }
const TRANSFER = /yurt dışındaki arama hizmetine \(Brave Search, ABD\)/

let latest: string[] = []
function Harness({ tools, installed }: { tools: string[]; installed: boolean }) {
  const base = fromAssistant({
    name: "Araştırma",
    collection_ids: [],
    definition: { model: "strong", system_prompt: "x", tools, skills: [] },
  } as unknown as Assistant)
  const form = useForm<WizardValues>({ defaultValues: base }) as Form
  const values = useWatch({ control: form.control, name: "tools" })
  useEffect(() => {
    latest = values
  }, [values])
  return <StepCapabilities form={form} webSearchAvailable={installed} />
}

async function renderCard({
  tools = [],
  installed = true,
  allowed,
  failed = false,
}: {
  tools?: string[]
  installed?: boolean
  allowed?: boolean
  failed?: boolean
}) {
  const reply = (status: number, body: unknown) =>
    Promise.resolve(new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } }))
  const fetch = vi.fn((url: string) =>
    !url.endsWith("/tenants/me/web-search")
      ? new Promise<Response>(() => {})
      : failed
        ? reply(500, { error: { code: "internal", message: "x", request_id: "r" } })
        : allowed !== undefined
          ? reply(200, { allowed, editable: false, set_by: null, monthly_limit: 300 })
          : new Promise<Response>(() => {})
  )
  vi.stubGlobal("fetch", fetch)
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <QueryClientProvider client={client}>
      <Harness tools={tools} installed={installed} />
    </QueryClientProvider>
  )
  const user = userEvent.setup()
  await user.click(screen.getByRole("button", { name: /Araçlar/ }))
  return { user, fetch }
}

afterEach(() => {
  vi.unstubAllGlobals()
  latest = []
})

describe("sihirbaz › İnternette ara kartı (WA)", () => {
  it("seçince tools'a web_search girer, aktarım notu görünür; kapatınca çıkar", async () => {
    const { user } = await renderCard({ tools: ["search_documents"], allowed: true })
    const toggle = screen.getByRole("checkbox", SWITCH)
    expect(toggle).toHaveAccessibleDescription("İnternette arar; cevapta kaynak adresini gösterir.")
    expect(screen.queryByText(TRANSFER)).toBeNull()

    await user.click(toggle)
    expect(latest).toEqual(["search_documents", "web_search"])
    expect(screen.getByText(TRANSFER)).toBeInTheDocument()

    await user.click(toggle)
    expect(latest).toEqual(["search_documents"])
  })

  it("web_search Araçlar'da bir kez (İnternet alt başlığında); sayaç görünen satırlarla tutarlı", async () => {
    await renderCard({ tools: ["web_search"], allowed: true })
    const tools = screen.getByRole("group", { name: "Araçlar" })
    expect(within(tools).getAllByRole("checkbox", SWITCH)).toHaveLength(1)
    expect(within(screen.getByRole("group", { name: "İnternet" })).getByRole("checkbox", SWITCH)).toBeChecked()
    expect(screen.getByRole("button", { name: /Araçlar/ })).toHaveTextContent(
      `1/${within(tools).getAllByRole("checkbox").length}`
    )
  })

  it("kurulumda kapalı: seçilebilir (ayar saklanır), rozet ve not görünür, kurum ayarı okunmaz (ATA)", async () => {
    const { user, fetch } = await renderCard({ installed: false })
    const toggle = screen.getByRole("checkbox", SWITCH)
    expect(toggle).toBeEnabled()
    expect(toggle.closest("label")).toHaveTextContent("Kurulumda kapalı")
    expect(screen.getByText(/İnternette arama bu kurulumda henüz kapalı/)).toBeInTheDocument()
    expect(fetch.mock.calls.some(([url]) => String(url).includes("web-search"))).toBe(false)
    await user.click(toggle)
    expect(latest).toEqual(["web_search"])
  })

  it("kurulumda kapalıyken seçili kalmışsa kapatılabilir", async () => {
    const { user } = await renderCard({ tools: ["web_search"], installed: false })
    const toggle = screen.getByRole("checkbox", SWITCH)
    expect(toggle).toBeEnabled()
    await user.click(toggle)
    expect(latest).toEqual([])
  })

  it("kurumda kapalı: seçilebilir ama asistanın aramayacağı ve ayarın yeri yazılır", async () => {
    await renderCard({ allowed: false })
    expect(await screen.findByText(/Kurumunda internette arama kapalı/)).toBeInTheDocument()
    expect(screen.getByText("Koruma › İnternette arama")).toBeInTheDocument()
    expect(screen.getByRole("checkbox", SWITCH)).toBeEnabled()
    expect(screen.getByRole("checkbox", SWITCH).closest("label")).toHaveTextContent("Kurumda kapalı")
  })

  it("kurumda açık: kurum notu yok", async () => {
    const { fetch } = await renderCard({ allowed: true })
    await vi.waitFor(() =>
      expect(fetch.mock.calls.some(([url]) => String(url).endsWith("/tenants/me/web-search"))).toBe(true)
    )
    expect(screen.queryByText(/Kurumunda internette arama kapalı/)).toBeNull()
  })

  it("kurum ayarı okunamazsa kısa hata notu; anahtar yine kullanılabilir", async () => {
    await renderCard({ failed: true })
    expect(await screen.findByText(/Kurumun internette arama ayarı okunamadı/)).toBeInTheDocument()
    expect(screen.queryByText(/Kurumunda internette arama kapalı/)).toBeNull()
    expect(screen.getByRole("checkbox", SWITCH)).toBeEnabled()
  })
})
