/** Araçlar penceresi: açılışta sunucunun güncel listesiyle başlar, önbellekteki kopyayla değil (security C1). */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { render, screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, expect, it, vi } from "vitest"

import { Dialog, DialogContent } from "@/components/ui/dialog"
import type { McpConnection } from "@/features/mcp/types"
import { mcpKeys } from "../../api"
import { ToolsForm } from "./tools-form"

const CACHED = {
  id: "c-1",
  slug: "jira",
  name: "Jira",
  status: "approved",
  enabled_tools: ["ara"],
  write_tools: ["kayit_ac"],
} as unknown as McpConnection
const TOOLS = { tools: [tool("ara", true), tool("kayit_ac", false)] }

function tool(name: string, read_only: boolean) {
  return { name, description: name, read_only, destructive: false, schema_tokens: 10 }
}
const json = (status: number, body: unknown) =>
  new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } })

/** `list`: bağlantı listesinin yanıtı; dönen dizi yazma gövdeleri. */
function open(list: () => Response) {
  const bodies: unknown[] = []
  vi.stubGlobal(
    "fetch",
    vi.fn((url: string, init?: RequestInit) => {
      if (init?.method === "PUT") {
        bodies.push(JSON.parse(typeof init.body === "string" ? init.body : "null"))
        return Promise.resolve(json(200, {}))
      }
      if (url.endsWith("/mcp/connections")) return Promise.resolve(list())
      return Promise.resolve(json(200, url.endsWith("/tools") ? TOOLS : []))
    })
  )
  const client = new QueryClient({ defaultOptions: { queries: { retry: false, staleTime: Infinity } } })
  client.setQueryData(mcpKeys.connections, [CACHED])
  render(
    <QueryClientProvider client={client}>
      <Dialog open>
        <DialogContent>
          <ToolsForm connection={CACHED} onDone={vi.fn()} />
        </DialogContent>
      </Dialog>
    </QueryClientProvider>
  )
  return bodies
}

afterEach(() => vi.unstubAllGlobals())

it("arada kapatılan yazma aracı işaretsiz gelir ve kaydedince geri açılmaz", async () => {
  const bodies = open(() => json(200, [{ ...CACHED, write_tools: [] }]))
  expect(await screen.findByRole("checkbox", { name: /kayit_ac/ })).not.toBeChecked()
  await userEvent.click(screen.getByRole("button", { name: "Araçları kaydet" }))
  await waitFor(() => expect(bodies).toEqual([{ tools: ["ara"], write_tools: [] }]))
})

it("güncel liste okunamazsa eski kopyayla düzenletmez", async () => {
  open(() => json(403, { error: { code: "forbidden", message: "x", request_id: "r" } }))
  expect(await screen.findByRole("alert")).toHaveTextContent("Bu işlem için yetkin yok")
  expect(screen.queryByRole("button", { name: "Araçları kaydet" })).toBeNull()
})
