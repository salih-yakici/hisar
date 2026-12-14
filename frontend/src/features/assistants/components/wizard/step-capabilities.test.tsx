/** Yetenekler adımı (SAS): kapalı yetenek tek satır (kısa açıklama), açınca uzun açıklama ve alt ayarlar; kapalıyken
 * de görünmesi gereken notlar (kurulumda kapalı, betikli skill) görünür kalır. */
import { useEffect } from "react"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { useForm } from "react-hook-form"
import { afterEach, describe, expect, it, vi } from "vitest"

import { StepCapabilities } from "@/features/assistants/components/wizard/step-capabilities"
import type { Form } from "@/features/assistants/components/wizard/wizard-parts"
import type { WizardValues } from "@/features/assistants/schemas"
import type { Assistant } from "@/features/assistants/types"
import { fromAssistant } from "@/features/assistants/wizard-values"

const SCRIPTED = {
  slug: "rapor",
  name: "Rapor yazımı",
  description: "Rapor",
  kind: "task",
  files: ["build.py"],
  suggested_for: [],
  source: "builtin",
}
const done = (data: unknown[] = []) => ({ isPending: false, isError: false, isSuccess: true, data })
vi.mock("@/features/assistants/hooks/use-assistants", () => ({
  useSkills: () => done([SCRIPTED]),
  useMcpConnections: () => done(),
  useAssistants: () => done(),
  useAssistantVoices: () => done(),
}))
vi.mock("@tanstack/react-router", () => ({
  Link: ({ children }: { children: React.ReactNode }) => <a href="/">{children}</a>,
}))

const LONG_CODE = /Asistan hesap ve veri işlemeyi kodla yapar/
const SHORT_CODE = "Hesap, tablo ve dosya işini yalıtılmış ortamda kodla yapar."

let available = true
let toolsError: string | undefined
function Harness({ skills }: { skills: string[] }) {
  const base = fromAssistant({
    name: "Rapor",
    collection_ids: [],
    definition: { model: "strong", system_prompt: "x", tools: [], skills },
  } as unknown as Assistant)
  const form = useForm<WizardValues>({ defaultValues: base }) as Form
  useEffect(() => {
    if (toolsError) form.setError("tools", { message: toolsError })
  }, [form])
  return (
    <>
      <button type="button" onClick={() => form.clearErrors("tools")}>
        hatayı temizle
      </button>
      <StepCapabilities form={form} codeExecAvailable={available} />
    </>
  )
}

function renderStep(skills: string[] = []) {
  vi.stubGlobal(
    "fetch",
    vi.fn(() => new Promise(() => {}))
  )
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <QueryClientProvider client={client}>
      <Harness skills={skills} />
    </QueryClientProvider>
  )
  return userEvent.setup()
}

afterEach(() => {
  vi.unstubAllGlobals()
  available = true
  toolsError = undefined
})

describe("sihirbaz › Yetenekler: kapalı yetenek tek satır (SAS)", () => {
  it("kapalı Kod çalıştırma: kısa açıklama var, uzun açıklama ve alt ayar yok; açınca ikisi de görünür", async () => {
    const user = renderStep()
    const code = screen.getByRole("switch", { name: "Kod çalıştırma (sandbox)" })
    expect(code).toHaveAccessibleDescription(SHORT_CODE)
    expect(screen.queryByText(LONG_CODE)).toBeNull()
    expect(screen.queryByRole("switch", { name: "İnternete çıkabilir" })).toBeNull()

    await user.click(code)
    expect(screen.getByText(LONG_CODE)).toBeInTheDocument()
    expect(code).toHaveAccessibleDescription(expect.stringMatching(LONG_CODE))
    expect(screen.getByRole("switch", { name: "İnternete çıkabilir" })).toBeInTheDocument()
  })

  it("öteki yetenekler kapalıyken de tek satır; anahtar adları aynı", () => {
    renderStep()
    expect(screen.getByRole("switch", { name: "Web tarayıcısı" })).toHaveAccessibleDescription(
      "İzin verilen sitelerde sayfa açar ve okur; işlem yapmadan önce onay ister."
    )
    expect(screen.getByRole("switch", { name: "Ses kanalı" })).toHaveAccessibleDescription(
      "Kullanıcı asistanla sesli konuşur."
    )
    expect(screen.queryByText(/söylediği yazıya dökülür/)).toBeNull()
  })

  it("kurulumda kapalı notu ve betikli skill uyarısı kapalı anahtarda da görünür", () => {
    available = false
    renderStep(["rapor"])
    expect(screen.getByRole("switch", { name: "Kod çalıştırma (sandbox)" })).toBeDisabled()
    expect(screen.getByText(/Kod çalıştırma bu kurulumda henüz kapalı/)).toBeInTheDocument()
    expect(screen.getByText(/Seçili skill betik içeriyor \(Rapor yazımı\)/)).toBeInTheDocument()
  })
})

describe("sihirbaz › Yetenekler: hatalı grup (SAS inceleme)", () => {
  it("hata Araçlar'ı açar; hata düzelince açık kalır", async () => {
    toolsError = "En çok 4 araç seçebilirsin."
    const user = renderStep()
    const tools = screen.getByRole("button", { name: /Araçlar/ })
    expect(tools).toHaveAttribute("aria-expanded", "true")
    expect(screen.getByText("En çok 4 araç seçebilirsin.")).toBeInTheDocument()
    await user.click(screen.getByRole("button", { name: "hatayı temizle" }))
    expect(screen.queryByText("En çok 4 araç seçebilirsin.")).toBeNull()
    expect(tools).toHaveAttribute("aria-expanded", "true")
  })
})
