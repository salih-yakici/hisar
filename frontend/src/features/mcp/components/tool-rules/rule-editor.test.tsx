import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { render, screen } from "@testing-library/react"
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
function stubApi({ users = [() => json(200, APPROVERS)] }: { users?: (() => Response)[] } = {}) {
  const saved: ToolRuleInput[] = []
  let userCalls = 0
  const fetch = vi.fn((url: string, init?: RequestInit) => {
    if (init?.method === "POST" || init?.method === "PUT") {
      const body = JSON.parse(String(init.body)) as ToolRuleInput
      saved.push(body)
      return Promise.resolve(json(200, { ...body, id: "r-1", position: 1 }))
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
