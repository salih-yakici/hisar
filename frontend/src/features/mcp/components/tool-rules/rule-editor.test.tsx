import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { fireEvent, render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, describe, expect, it, vi } from "vitest"

import { Dialog, DialogContent } from "@/components/ui/dialog"
import type { McpConnection, McpTools, ToolRule, ToolRuleInput } from "../../types"
import { RuleEditor } from "./rule-editor"

const CONNECTION = {
  id: "c-1",
  slug: "crm",
  name: "CRM",
  catalog_slug: null,
  url: "http://crm",
  hosting: "remote",
  status: "approved",
  review_note: null,
  enabled_tools: ["update_record"],
  created_at: "2026-11-01T00:00:00Z",
  reviewed_at: null,
} as unknown as McpConnection
const TOOLS = {
  connection: "crm",
  tools: [
    {
      name: "update_record",
      title: null,
      description: "Kaydı günceller",
      read_only: false,
      enabled: true,
      write_enabled: true,
      input_schema: { type: "object", properties: { amount: { type: "number" }, owner: { type: "string" } } },
    },
    { name: "read_record", title: null, description: "Okur", read_only: true, enabled: true, write_enabled: false },
  ],
} as unknown as McpTools
const APPROVERS = [
  { id: "u-1", email: "mudur@kurum.test", role: "admin", permissions: ["platform.approvals.review"] },
  { id: "u-2", email: "uye@kurum.test", role: "member", permissions: [] },
]

function json(status: number, body: unknown) {
  return new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } })
}
const failure = () => json(500, { error: { code: "internal_error", message: "raw english", request_id: "r-1" } })

/** GET uçları + kaydetme; `users` yanıtı sırayla verilebilir (önce hata, yeniden denemede liste). */
function stubApi({
  users = [() => json(200, APPROVERS)],
  save,
}: { users?: (() => Response)[]; save?: () => Response } = {}) {
  const saved: ToolRuleInput[] = []
  let userCalls = 0
  const fetch = vi.fn((url: string, init?: RequestInit) => {
    if (init?.method === "POST" || init?.method === "PUT") {
      const body = JSON.parse(String(init.body)) as ToolRuleInput
      saved.push(body)
      return Promise.resolve(save ? save() : json(200, { ...body, id: "r-1", position: 1 }))
    }
    if (url.endsWith("/mcp/connections/c-1/tools")) return Promise.resolve(json(200, TOOLS))
    if (url.endsWith("/assistants")) return Promise.resolve(json(200, []))
    if (url.endsWith("/users")) return Promise.resolve(users[Math.min(userCalls++, users.length - 1)]())
    return Promise.resolve(json(404, {}))
  })
  vi.stubGlobal("fetch", fetch)
  return { fetch, saved }
}

function renderEditor(rule: ToolRule | null = null, onDone = vi.fn()) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } })
  render(
    <QueryClientProvider client={client}>
      <Dialog open>
        <DialogContent>
          <RuleEditor rule={rule} connections={[CONNECTION]} onDone={onDone} />
        </DialogContent>
      </Dialog>
    </QueryClientProvider>
  )
  return onDone
}

const SECOND_RULE = {
  id: "r-9",
  position: 1,
  name: "Büyük tutar",
  connection: "crm",
  tool: "update_record",
  conditions: [],
  effect: "second",
  message: "",
  assistants: [],
  channels: [],
  enabled: true,
  approvers: [],
} as unknown as ToolRule

afterEach(() => vi.unstubAllGlobals())

describe("RuleEditor › ikinci kişi onaylar", () => {
  it("onaylayıcı listesi yüklenemezse hata durumu görünür ve kaydetme engellenir", async () => {
    const { saved } = stubApi({ users: [failure, () => json(200, APPROVERS)] })
    renderEditor(SECOND_RULE)
    const group = await screen.findByRole("group", { name: "Onaylayıcılar" })
    expect(await screen.findByText("Yöneticiler yüklenemedi; liste gelmeden kural kaydedilemez.")).toBeInTheDocument()
    expect(screen.getByRole("alert")).not.toHaveTextContent("raw english")
    expect(screen.getByRole("button", { name: "Kuralı kaydet" })).toBeDisabled()
    expect(saved).toHaveLength(0)

    await userEvent.click(screen.getByRole("button", { name: "Tekrar dene" }))
    expect(await screen.findByRole("checkbox", { name: "mudur@kurum.test" })).toBeInTheDocument()
    expect(group).toHaveTextContent("Seçmezsen işlemi isteyenden başka herhangi bir yönetici onaylar.")
    expect(screen.getByRole("button", { name: "Kuralı kaydet" })).toBeEnabled()
  })

  it("yalnızca onay inceleme izni olanlar listelenir; seçilen onaylayıcı kaydedilir", async () => {
    const { saved } = stubApi()
    const onDone = renderEditor(SECOND_RULE)
    await userEvent.click(await screen.findByRole("checkbox", { name: "mudur@kurum.test" }))
    expect(screen.queryByRole("checkbox", { name: "uye@kurum.test" })).not.toBeInTheDocument()
    await userEvent.click(screen.getByRole("button", { name: "Kuralı kaydet" }))
    await vi.waitFor(() => expect(onDone).toHaveBeenCalled())
    expect(saved[0]).toMatchObject({ effect: "second", approvers: ["u-1"] })
  })
})

describe("RuleEditor › koşul, etki, kanal", () => {
  async function startRule(name = "Tutar sınırı") {
    renderEditor(null)
    await userEvent.type(screen.getByLabelText("Kural adı"), name)
    await screen.findByRole("option", { name: "update_record" })
  }

  it("ad boşken ve sayı isteyen koşulda sayı yokken kaydedilmez; düzeltilince koşul gövdede", async () => {
    const { saved } = stubApi()
    const onDone = renderEditor(null)
    await userEvent.click(screen.getByRole("button", { name: "Kuralı ekle" }))
    expect(await screen.findByText("Kurala bir ad ver.")).toBeInTheDocument()

    await userEvent.type(screen.getByLabelText("Kural adı"), "Tutar sınırı")
    await userEvent.selectOptions(await screen.findByLabelText("Araç"), "update_record")
    await userEvent.click(screen.getByRole("button", { name: "Koşul ekle" }))
    const field = screen.getByLabelText("1. koşulun alanı")
    expect(field).toHaveValue("amount") // şemadan ilk alan önerilir
    await userEvent.selectOptions(screen.getByLabelText("1. koşulun işlemi"), "gte")
    await userEvent.type(screen.getByLabelText("1. koşulun değeri"), "beş")
    await userEvent.click(screen.getByRole("button", { name: "Kuralı ekle" }))
    // doğrulama zodResolver ile eşzamansız: sonucu bekle (yükte yarış)
    await vi.waitFor(() => expect(screen.getByLabelText("1. koşulun değeri")).toHaveAttribute("aria-invalid", "true"))
    expect(saved).toHaveLength(0)

    await userEvent.clear(screen.getByLabelText("1. koşulun değeri"))
    await userEvent.type(screen.getByLabelText("1. koşulun değeri"), "5000,5")
    await userEvent.click(screen.getByRole("button", { name: "Kuralı ekle" }))
    await vi.waitFor(() => expect(onDone).toHaveBeenCalled())
    expect(saved[0]).toMatchObject({
      name: "Tutar sınırı",
      connection: "crm",
      tool: "update_record",
      effect: "deny",
      conditions: [{ field: "amount", op: "gte", value: "5000,5" }],
      approvers: [],
    })
  })

  it("değersiz işleçte değer alanı gizlenir ve değer null gider; koşul kaldırılabilir", async () => {
    const { saved } = stubApi()
    await startRule()
    await userEvent.click(screen.getByRole("button", { name: "Koşul ekle" }))
    await userEvent.click(screen.getByRole("button", { name: "Koşul ekle" }))
    await userEvent.type(screen.getByLabelText("1. koşulun alanı"), "owner")
    await userEvent.selectOptions(screen.getByLabelText("1. koşulun işlemi"), "exists")
    expect(screen.queryByLabelText("1. koşulun değeri")).not.toBeInTheDocument()
    await userEvent.click(screen.getByRole("button", { name: "2. koşulu kaldır" }))
    await userEvent.click(screen.getByRole("button", { name: "Kuralı ekle" }))
    await vi.waitFor(() => expect(saved).toHaveLength(1))
    expect(saved[0].conditions).toEqual([{ field: "owner", op: "exists", value: null }])
  })

  it("onay isteyen etkiler yalnızca onaylı yazma aracında seçilebilir; otomatik yalnızca tek araçta", async () => {
    stubApi()
    await startRule()
    // Bütün araçlar: onay iste / ikinci kişi seçilebilir (araç bazında değil), kendisi yapsın seçilemez
    expect(screen.getByRole("radio", { name: "Görevde kendisi yapsın" })).toBeDisabled()
    await userEvent.selectOptions(screen.getByLabelText("Araç"), "read_record")
    expect(screen.getByRole("radio", { name: "Onay iste" })).toBeDisabled()
    expect(screen.getByRole("radio", { name: "İkinci kişi onaylar" })).toBeDisabled()
    expect(screen.getByRole("radio", { name: "Görevde kendisi yapsın" })).toBeDisabled()
    expect(screen.getByText(/Onay iste yalnızca onaylı yazma için açılmış araçlarda/)).toBeInTheDocument()
    await userEvent.selectOptions(screen.getByLabelText("Araç"), "update_record")
    expect(screen.getByRole("radio", { name: "Onay iste" })).toBeEnabled()
    expect(screen.getByRole("radio", { name: "Görevde kendisi yapsın" })).toBeEnabled()
  })

  it("onay iste kuralında seçilen kanallar gövdede gider", async () => {
    const { saved } = stubApi()
    await startRule()
    await userEvent.selectOptions(screen.getByLabelText("Araç"), "update_record")
    await userEvent.click(screen.getByRole("radio", { name: "Onay iste" }))
    await userEvent.click(screen.getByRole("checkbox", { name: "API" }))
    await userEvent.click(screen.getByRole("checkbox", { name: "Gömülü pencere" }))
    await userEvent.click(screen.getByRole("button", { name: "Kuralı ekle" }))
    await vi.waitFor(() => expect(saved).toHaveLength(1))
    expect(saved[0]).toMatchObject({ effect: "approve", channels: ["api", "embed"] })
  })

  it("kendisi yapsın seçilince kanallar kilitli ve yalnızca görev kanalı gider", async () => {
    const { saved } = stubApi()
    await startRule()
    await userEvent.selectOptions(screen.getByLabelText("Araç"), "update_record")
    await userEvent.click(screen.getByRole("checkbox", { name: "API" }))
    await userEvent.click(screen.getByRole("radio", { name: "Görevde kendisi yapsın" }))
    expect(screen.getByRole("checkbox", { name: "Otonom görev" })).toBeChecked()
    expect(screen.getByRole("checkbox", { name: "API" })).toBeDisabled()
    expect(screen.getByRole("checkbox", { name: "API" })).not.toBeChecked()
    await userEvent.click(screen.getByRole("button", { name: "Kuralı ekle" }))
    await vi.waitFor(() => expect(saved).toHaveLength(1))
    expect(saved[0]).toMatchObject({ effect: "auto", channels: ["task"] })
  })
})

describe("RuleEditor › form doğrulaması", () => {
  it("ad sınırı aşılınca ad alanının altında ileti; kaydedilmez", async () => {
    const { saved } = stubApi()
    renderEditor(null)
    fireEvent.change(screen.getByLabelText("Kural adı"), { target: { value: "x".repeat(81) } })
    await userEvent.click(screen.getByRole("button", { name: "Kuralı ekle" }))
    expect(await screen.findByText("En fazla 80 karakter.")).toBeInTheDocument()
    expect(screen.getByLabelText("Kural adı")).toHaveAttribute("aria-invalid", "true")
    expect(saved).toHaveLength(0)
  })

  it("sunucunun alan hatası ilgili alanın altında", async () => {
    stubApi({
      save: () =>
        json(422, {
          error: {
            code: "validation_error",
            message: "raw english",
            request_id: "r-1",
            details: [{ field: "message", issue: "too_long" }],
          },
        }),
    })
    const onDone = renderEditor(null)
    await userEvent.type(screen.getByLabelText("Kural adı"), "Tutar sınırı")
    await userEvent.click(screen.getByRole("button", { name: "Kuralı ekle" }))
    expect(await screen.findByText("Geçersiz değer.")).toBeInTheDocument()
    expect(screen.getByLabelText("Mesaj (isteğe bağlı)")).toHaveAttribute("aria-invalid", "true")
    expect(onDone).not.toHaveBeenCalled()
  })
})
