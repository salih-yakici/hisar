/** "Sunum hazırla" satırı (SM, ATA): seçim `tools` listesine `create_presentation` yazar; kurulumda kapalıysa rozet ve
 * not görünür, yine seçilebilir (ayar saklanır); Araçlar'da bir kez çıkar. Kurumda kapalıysa (GY 9c) rozet ve not,
 * seçim silinmez; izinliye Ayarlar bağlantısı, izinsize "kurum yöneticisi açınca". */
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
import { tenantMeKeys } from "@/lib/tenant-limits/api"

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
function Harness({ tools, installed, canManage }: { tools: string[]; installed: boolean; canManage: boolean }) {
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
  return <StepCapabilities form={form} presentationsAvailable={installed} canManagePresentations={canManage} />
}

async function renderCard({
  tools = [],
  installed = true,
  tenantAllowed,
  canManage = false,
}: {
  tools?: string[]
  installed?: boolean
  /** Kurumun sunum anahtarı (`/tenants/me` limits); verilmezse yükleniyor (önerilen varsayılan: açık) */
  tenantAllowed?: 0 | 1
  canManage?: boolean
}) {
  vi.stubGlobal(
    "fetch",
    vi.fn(() => new Promise<Response>(() => {}))
  )
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  if (tenantAllowed !== undefined)
    client.setQueryData(tenantMeKeys.me, { limits: { presentations_allowed: tenantAllowed } })
  render(
    <QueryClientProvider client={client}>
      <Harness tools={tools} installed={installed} canManage={canManage} />
    </QueryClientProvider>
  )
  const user = userEvent.setup()
  await user.click(screen.getByRole("button", { name: /Araçlar/ }))
  return user
}

afterEach(() => {
  vi.unstubAllGlobals()
  latest = []
})

describe("sihirbaz › Sunum hazırla kartı (SM)", () => {
  it("seçince tools'a create_presentation girer, şablon notu görünür; kapatınca çıkar", async () => {
    const user = await renderCard({ tools: ["search_documents"] })
    const toggle = screen.getByRole("checkbox", SWITCH)
    expect(toggle).toHaveAccessibleDescription("İstenen sunumu kurum şablonuyla .pptx olarak üretir.")
    await user.click(toggle)
    expect(latest).toEqual(["search_documents", "create_presentation"])
    expect(screen.getByText("Ayarlar › Sunum şablonları")).toBeInTheDocument()
    await user.click(toggle)
    expect(latest).toEqual(["search_documents"])
  })

  it("Araçlar'da bir kez çıkar (Belge üretimi alt başlığında)", async () => {
    await renderCard({ tools: ["create_presentation"] })
    const tools = screen.getByRole("group", { name: "Araçlar" })
    expect(within(tools).getAllByRole("checkbox", SWITCH)).toHaveLength(1)
    expect(within(screen.getByRole("group", { name: "Belge üretimi" })).getByRole("checkbox", SWITCH)).toBeChecked()
  })

  it("kurulumda kapalı: rozet ve not görünür, yine seçilebilir (ATA)", async () => {
    const user = await renderCard({ installed: false })
    const toggle = screen.getByRole("checkbox", SWITCH)
    expect(toggle).toBeEnabled()
    expect(toggle.closest("label")).toHaveTextContent("Kurulumda kapalı")
    expect(screen.getByText(/Sunum hazırlama bu kurulumda henüz kapalı/)).toBeInTheDocument()
    await user.click(toggle)
    expect(latest).toEqual(["create_presentation"])
  })

  it("kurulumda kapalıyken seçili kalmış araç kapatılabilir", async () => {
    const user = await renderCard({ tools: ["create_presentation"], installed: false })
    const toggle = screen.getByRole("checkbox", SWITCH)
    expect(toggle).toBeEnabled()
    await user.click(toggle)
    expect(latest).toEqual([])
  })

  it("kurumda kapalı, izinli: rozet, not ve Ayarlar bağlantısı; seçilebilir (ATA)", async () => {
    await renderCard({ tenantAllowed: 0, canManage: true })
    expect(screen.getByRole("checkbox", SWITCH)).toBeEnabled()
    expect(screen.getByRole("checkbox", SWITCH).closest("label")).toHaveTextContent("Kurumda kapalı")
    expect(
      screen.getByText(/Kurumunda sunum hazırlama kapalı; açılana kadar asistan sunum hazırlamaz. Seçim saklanır./)
    ).toBeInTheDocument()
    expect(screen.getByText("Ayarlar › Sunum şablonları")).toBeInTheDocument()
    expect(screen.queryByText(/kurum yöneticisi/)).toBeNull()
  })

  it("kurumda kapalı, izinsiz: 'kurum yöneticisi açınca', bağlantı yok", async () => {
    await renderCard({ tenantAllowed: 0 })
    expect(screen.getByRole("checkbox", SWITCH)).toBeEnabled()
    expect(
      screen.getByText(
        "Kurumunda sunum hazırlama kapalı; kurum yöneticisi açınca asistan sunum hazırlar. Seçim saklanır."
      )
    ).toBeInTheDocument()
    expect(screen.queryByText("Ayarlar › Sunum şablonları")).toBeNull()
  })

  it("kurumda kapalıyken seçim silinmez; istenirse kapatılabilir", async () => {
    const user = await renderCard({ tools: ["search_documents", "create_presentation"], tenantAllowed: 0 })
    const toggle = screen.getByRole("checkbox", SWITCH)
    expect(toggle).toBeChecked()
    expect(toggle).toBeEnabled()
    expect(latest).toEqual(["search_documents", "create_presentation"])
    await user.click(toggle)
    expect(latest).toEqual(["search_documents"])
  })

  it("kurumda açık: kurum notu yok, anahtar etkin", async () => {
    await renderCard({ tenantAllowed: 1 })
    expect(screen.getByRole("checkbox", SWITCH)).toBeEnabled()
    expect(screen.queryByText(/Kurumunda sunum hazırlama kapalı/)).toBeNull()
  })

  it("kurulum kapalıysa kurum notu değil kurulum notu", async () => {
    await renderCard({ installed: false, tenantAllowed: 0 })
    expect(screen.getByText(/Sunum hazırlama bu kurulumda henüz kapalı/)).toBeInTheDocument()
    expect(screen.queryByText(/Kurumunda sunum hazırlama kapalı/)).toBeNull()
  })
})
