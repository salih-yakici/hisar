/** Yetenekler adımı (SAS, ATA): kapalı yetenek tek satır (kısa açıklama), açınca uzun açıklama ve alt ayarlar; kapalıyken
 * de görünmesi gereken notlar (kurulumda kapalı, betikli skill) görünür kalır. Bölümler katlı başlar. */
import { useEffect } from "react"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { render, screen, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { useForm } from "react-hook-form"
import { afterEach, describe, expect, it, vi } from "vitest"

import { StepCapabilities } from "@/features/assistants/components/wizard/step-capabilities"
import type { Form } from "@/features/assistants/components/wizard/wizard-parts"
import type { WizardValues } from "@/features/assistants/schemas"
import type { Assistant } from "@/features/assistants/types"
import { SERVER_ERROR_FIELDS, SERVER_FIELDS, fromAssistant } from "@/features/assistants/wizard-values"
import { StepKnowledge } from "@/features/assistants/components/wizard/step-basics"
import { ApiError } from "@/lib/api-error"
import { applyServerError } from "@/lib/form-errors"

const SCRIPTED = {
  slug: "rapor",
  name: "Rapor yazımı",
  description: "Rapor",
  category: "Veri",
  kind: "task",
  files: ["build.py"],
  suggested_for: [],
  source: "builtin",
}
const FORMAT = {
  slug: "maddeler",
  name: "Madde madde özet",
  description: "Cevabı kısa maddelerle verir.",
  category: "Biçim",
  kind: "format",
  files: [],
  suggested_for: [],
  source: "builtin",
}
const SHORT = {
  ...FORMAT,
  slug: "kisa",
  name: "Kısa ve doğrudan",
  description: "Girişsiz cevaplar.",
  category: "Üslup",
}
const done = (data: unknown[] = []) => ({ isPending: false, isError: false, isSuccess: true, data })
vi.mock("@/features/assistants/hooks/use-assistants", () => ({
  useSkills: () => done([SCRIPTED, FORMAT, SHORT]),
  useMcpConnections: () => done(),
  useAssistants: () => done(),
  useAssistantVoices: () => done(),
}))
vi.mock("@/lib/collections/hooks", () => ({ useCollectionChoices: () => done() }))
vi.mock("@tanstack/react-router", () => ({
  Link: ({ children }: { children: React.ReactNode }) => <a href="/">{children}</a>,
}))

const LONG_CODE = /Asistan hesap ve veri işlemeyi kodla yapar/
const SHORT_CODE = "Hesap, tablo ve dosya işini yalıtılmış ortamda kodla yapar."

let available = true
let knowledge = false
const SERVER = "server"
let toolsError: string | undefined
function Harness({ skills, tools, codeExec }: { skills: string[]; tools: string[]; codeExec: boolean }) {
  const base = fromAssistant({
    name: "Rapor",
    collection_ids: [],
    definition: { model: "strong", system_prompt: "x", tools, skills, code_exec: codeExec },
  } as unknown as Assistant)
  const form = useForm<WizardValues>({ defaultValues: base }) as Form
  useEffect(() => {
    if (toolsError === SERVER)
      applyServerError(form, new ApiError(422, "tool_limit_reached", "r"), SERVER_ERROR_FIELDS, SERVER_FIELDS)
    else if (toolsError) form.setError("tools", { message: toolsError })
  }, [form])
  return (
    <>
      <button type="button" onClick={() => form.clearErrors("tools")}>
        hatayı temizle
      </button>
      {knowledge ? <StepKnowledge form={form} /> : <StepCapabilities form={form} codeExecAvailable={available} />}
    </>
  )
}

function renderStep(skills: string[] = [], tools: string[] = [], codeExec = false) {
  vi.stubGlobal(
    "fetch",
    vi.fn(() => new Promise(() => {}))
  )
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <QueryClientProvider client={client}>
      <Harness skills={skills} tools={tools} codeExec={codeExec} />
    </QueryClientProvider>
  )
  return userEvent.setup()
}

afterEach(() => {
  vi.unstubAllGlobals()
  available = true
  knowledge = false
  toolsError = undefined
})

const openSection = (user: ReturnType<typeof userEvent.setup>, name: RegExp) =>
  user.click(screen.getByRole("button", { name }))

describe("sihirbaz › Yetenekler: kapalı yetenek tek satır (SAS)", () => {
  it("kapalı Kod çalıştırma: kısa açıklama var, uzun açıklama ve alt ayar yok; açınca ikisi de görünür", async () => {
    const user = renderStep()
    await openSection(user, /Araçlar/)
    const code = screen.getByRole("checkbox", { name: "Kod çalıştırma (sandbox)" })
    expect(code).toHaveAccessibleDescription(SHORT_CODE)
    expect(screen.queryByText(LONG_CODE)).toBeNull()
    expect(screen.queryByRole("switch", { name: "İnternete çıkabilir" })).toBeNull()

    await user.click(code)
    expect(screen.getByText(LONG_CODE)).toBeInTheDocument()
    expect(code).toHaveAccessibleDescription(expect.stringMatching(LONG_CODE))
    expect(screen.getByRole("switch", { name: "İnternete çıkabilir" })).toBeInTheDocument()
  })

  it("öteki yetenekler kapalıyken de tek satır; anahtar adları aynı", async () => {
    const user = renderStep()
    await openSection(user, /Araçlar/)
    await openSection(user, /Sesli görüşme/)
    expect(screen.getByRole("checkbox", { name: "Web tarayıcısı" })).toHaveAccessibleDescription(
      "İzin verilen sitelerde sayfa açar ve okur; işlem yapmadan önce onay ister."
    )
    expect(screen.getByRole("switch", { name: "Ses kanalı" })).toHaveAccessibleDescription(
      "Kullanıcı asistanla sesli konuşur."
    )
    expect(screen.queryByText(/söylediği yazıya dökülür/)).toBeNull()
  })

  it("kurulumda kapalı notu ve betikli skill uyarısı kapalı anahtarda da görünür; satır pasif ve rozetli", async () => {
    available = false
    const user = renderStep(["rapor"])
    await openSection(user, /Araçlar/)
    const code = screen.getByRole("checkbox", { name: "Kod çalıştırma (sandbox)" })
    expect(code).toBeDisabled()
    expect(code.closest("label")).toHaveTextContent("Kurulumda kapalı")
    expect(screen.getByText(/Kod çalıştırma bu kurulumda henüz kapalı/)).toBeInTheDocument()
    expect(screen.getByText(/Seçili skill betik içeriyor \(Rapor yazımı\)/)).toBeInTheDocument()
  })

  it("Web tarayıcısı kurulumda kapalıyken pasif; rozet ve neden görünür", async () => {
    const user = renderStep() // tarayıcı kurulumda kapalı (varsayılan)
    await openSection(user, /Araçlar/)
    const browser = screen.getByRole("checkbox", { name: "Web tarayıcısı" })
    expect(browser).toBeDisabled()
    expect(browser.closest("label")).toHaveTextContent("Kurulumda kapalı")
    expect(screen.getByText(/Web tarayıcısı bu kurulumda henüz kapalı/)).toBeInTheDocument()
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

describe("sihirbaz › Yetenekler: katlı beş bölüm (ATA Kabul 1–2)", () => {
  it("adım açılınca yalnızca beş bölüm başlığı, sırayla ve kapalı; başlıkta seçilenlerin adı ve sayaç", () => {
    renderStep(["rapor"], ["search_documents", "calculate", "web_search"], true)
    const heads = screen.getAllByRole("button", { expanded: false })
    expect(heads.map((b) => b.querySelector(".font-medium")?.textContent)).toEqual([
      "Araçlar",
      "Bağlı sistemler (MCP)",
      "Skill'ler",
      "Alt asistanlar",
      "Sesli görüşme",
    ])
    expect(screen.queryByRole("checkbox")).toBeNull()
    const tools = screen.getByRole("button", { name: /Araçlar/ })
    // Sayaç görünen satırları sayar: Hesapla + Kod + İnternette ara + Tarayıcı + Sunum = 5 (belge araçları Bilgi
    // tabanı'nda, K1; tanımdaki belge aracı bu sayaca girmez)
    expect(tools).toHaveTextContent("Hesapla, Kod çalıştırma (sandbox), İnternette ara")
    expect(tools).toHaveTextContent("3/5")
    expect(screen.getByRole("button", { name: /Skill'ler/ })).toHaveTextContent("Rapor yazımı")
    expect(screen.getByRole("button", { name: /Bağlı sistemler/ })).toHaveTextContent("Seçilmedi")
    expect(screen.getByRole("button", { name: /Sesli görüşme/ })).toHaveTextContent("Kapalı")
  })

  it("yerleşik araçların hepsi Araçlar'da, alt başlıkla gruplu ve birer kez", async () => {
    const user = renderStep()
    await openSection(user, /Araçlar/)
    const group = (name: string) => screen.getByRole("group", { name })
    const names = (name: string) =>
      within(group(name))
        .getAllByRole("checkbox")
        .map((c) => c.getAttribute("id"))
    expect(names("Hesap ve kod")).toEqual(["wz-tool-calculate", "wz-code"])
    expect(names("İnternet")).toEqual(["wz-web-search", "wz-browser"])
    expect(names("Belge üretimi")).toEqual(["wz-presentation"])
    expect(within(screen.getByRole("group", { name: "Araçlar" })).getAllByRole("checkbox")).toHaveLength(5)
    expect(screen.queryByRole("checkbox", { name: /Dokümanlarda ara/ })).toBeNull()
    expect(screen.getByText(/Belge araçları .* Bilgi tabanı adımında/)).toBeInTheDocument()
  })

  it("skill araması ad, açıklama ve kategoride; eşleşme yoksa yönlendiren metin", async () => {
    const user = renderStep()
    await openSection(user, /Skill'ler/)
    const search = screen.getByRole("searchbox", { name: "Skill'lerde ara" })
    expect(screen.getByRole("group", { name: "Görev" })).toBeInTheDocument()
    expect(screen.getByRole("group", { name: "Biçim" })).toBeInTheDocument()
    await user.type(search, "üslup") // kategori
    expect(screen.getByRole("checkbox", { name: "Kısa ve doğrudan" })).toBeInTheDocument()
    expect(screen.queryByRole("checkbox", { name: "Rapor yazımı" })).toBeNull()
    expect(screen.queryByRole("checkbox", { name: "Madde madde özet" })).toBeNull()
    expect(screen.getByText("1 sonuç")).toBeInTheDocument()
    await user.clear(search)
    await user.type(search, "MADDELER") // açıklama, büyük harf
    expect(screen.getByRole("checkbox", { name: "Madde madde özet" })).toBeInTheDocument()
    await user.clear(search)
    await user.type(search, "jira")
    expect(screen.queryByRole("checkbox")).toBeNull()
    expect(screen.getByText(/“jira” ile eşleşen skill yok/)).toBeInTheDocument()
  })

  it("açılışta seçili skill üstte; işaretleyince sıra kaymaz", async () => {
    const user = renderStep(["maddeler"])
    await openSection(user, /Skill'ler/)
    const order = () =>
      within(screen.getByRole("group", { name: "Biçim" }))
        .getAllByRole("checkbox")
        .map((c) => c.getAttribute("id"))
    // Grup içinde seçili üstte, sonra ada göre (Kısa < Madde)
    expect(order()).toEqual(["wz-skill-maddeler", "wz-skill-kisa"])
    await user.click(screen.getByRole("checkbox", { name: "Kısa ve doğrudan" }))
    expect(order()).toEqual(["wz-skill-maddeler", "wz-skill-kisa"])
  })

  it("artık bulunmayan skill seçiliyse Skill'ler bölümü açık başlar ve uyarı görünür", () => {
    renderStep(["silinmis"])
    expect(screen.getByRole("button", { name: /Skill'ler/ })).toHaveAttribute("aria-expanded", "true")
    expect(screen.getByText(/Artık bulunmayan skill seçili: silinmis/)).toBeInTheDocument()
  })
})

describe("sihirbaz › araç sınırı hatası (ATA teslim notu 3)", () => {
  const MESSAGE = "Asistanın araç sınırına ulaştın. Birkaç aracı kaldır."
  it("sunucunun tool_limit_reached hatası Araçlar bölümünü açar ve orada görünür", () => {
    toolsError = SERVER
    renderStep([], ["search_documents", "calculate"])
    expect(screen.getByRole("button", { name: /Araçlar/ })).toHaveAttribute("aria-expanded", "true")
    expect(screen.getByText(MESSAGE)).toBeInTheDocument()
  })

  it("aynı hata Bilgi tabanı › Belgeleri nasıl kullansın?'da da görünür (belge araçları sınıra sayılır)", () => {
    toolsError = SERVER
    knowledge = true
    renderStep([], ["search_documents", "calculate"])
    const section = screen.getByRole("region", { name: "Belgeleri nasıl kullansın?" })
    expect(within(section).getByText(MESSAGE)).toBeInTheDocument()
    expect(within(section).getByRole("checkbox", { name: "Dokümanlarda ara" })).toBeChecked()
  })
})
