import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, describe, expect, it, vi } from "vitest"

import { AccessHistoryList } from "./access-history-list"

function json(body: unknown) {
  return new Response(JSON.stringify(body), { status: 200, headers: { "content-type": "application/json" } })
}

function setup(pages: unknown[][]) {
  const fetch = vi.fn((url: string) => Promise.resolve(json(url.includes("before=") ? pages[1] : pages[0])))
  vi.stubGlobal("fetch", fetch)
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <QueryClientProvider client={client}>
      <AccessHistoryList filters={{ user: "u2" }} roleName={() => "Asistan tasarımcısı"} emptyText="Boş" />
    </QueryClientProvider>
  )
  return fetch
}

afterEach(() => vi.unstubAllGlobals())

const changed = {
  id: 7,
  at: "2026-11-22T10:00:00Z",
  action: "user.access_changed",
  cause: "role.granted",
  actor: { id: "u1", email: "ayse@acme.test" },
  target: { id: "u2", email: "mehmet@acme.test" },
  via: "rol:k-tasarim",
  permissions_added: ["studio.assistants.manage"],
  permissions_removed: [],
  groups_added: [],
  groups_removed: [],
  roles_added: [],
  roles_removed: [],
}

describe("erişim geçmişi listesi (EG)", () => {
  it("satır, fark özeti ve ayrıntı; kişi süzgeci istekte", async () => {
    const fetch = setup([[changed]])
    expect(await screen.findByText(/kişisinin erişimi değişti/)).toBeTruthy()
    expect(screen.getByText("+1 izin")).toBeTruthy()
    expect(String(fetch.mock.calls[0][0])).toContain("user=u2")
    await userEvent.click(screen.getByRole("button", { name: /Ayrıntı/ }))
    expect(screen.getByText("Kazanılan izinler")).toBeTruthy()
  })

  it("boş durum metni", async () => {
    setup([[]])
    expect(await screen.findByText("Boş")).toBeTruthy()
  })
})
