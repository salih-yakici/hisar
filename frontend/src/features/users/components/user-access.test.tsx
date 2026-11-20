import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { createMemoryHistory, createRootRoute, createRouter, RouterProvider } from "@tanstack/react-router"
import { render, screen, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, describe, expect, it, vi } from "vitest"

import type { User, UserAccess } from "../types"
import { UsersTable } from "./users-table"

const AYSE: User = {
  id: "00000000-0000-0000-0000-000000000002",
  email: "ayse@kurum.test",
  role: "member",
  groups: ["finans"],
  permissions: ["voice.use", "knowledge.collections.view", "knowledge.collections.manage"],
}
const ACCESS: UserAccess = {
  roles: [
    { role: "rol:member", key: "member", group: null, default: false },
    { role: "rol:k-editor", key: "editor", group: "finans", default: false },
  ],
  groups: ["finans"],
  permissions: [
    { name: "voice.use", sources: [{ role: "rol:member", group: null, default: false, implied_by: null }] },
    {
      name: "knowledge.collections.manage",
      sources: [{ role: "rol:k-editor", group: "finans", default: false, implied_by: null }],
    },
    {
      name: "knowledge.collections.view",
      sources: [{ role: "rol:k-editor", group: "finans", default: false, implied_by: "knowledge.collections.manage" }],
    },
  ],
}
const ROLES = [
  {
    key: "editor",
    name: "rol:k-editor",
    display_name: "Bilgi editörü",
    description: "",
    system: false,
    permissions: [],
  },
]

function json(status: number, body: unknown) {
  return new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } })
}

function renderTable(perms: string[], access: () => Response = () => json(200, ACCESS)) {
  vi.stubGlobal(
    "fetch",
    vi.fn((url: string) => Promise.resolve(url.endsWith("/access") ? access() : json(200, ROLES)))
  )
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  // Kaynaklar bölümü kaynağa bağlantı verir (YT3): yönlendirici bağlamı
  const router = createRouter({
    routeTree: createRootRoute({
      component: () => <UsersTable users={[AYSE]} actorPerms={perms} actorEmail="ben@kurum.test" />,
    }),
    history: createMemoryHistory({ initialEntries: ["/"] }),
  })
  return render(
    <QueryClientProvider client={client}>
      <RouterProvider router={router} />
    </QueryClientProvider>
  )
}

afterEach(() => vi.unstubAllGlobals())

describe("Kişi › Erişim (neden yetkili)", () => {
  it("izin → kaynak, modüle göre gruplu; grup üzerinden ve kapsanan izin ayrı yazılır", async () => {
    const user = userEvent.setup()
    renderTable(["platform.users.view", "platform.roles.view"])
    await user.click(
      await within(await screen.findByRole("table")).findByRole("button", { name: "ayse@kurum.test kişisinin erişimi" })
    )
    const knowledge = await screen.findByRole("region", { name: "Bilgi tabanı" })
    expect(within(knowledge).getAllByText("Bilgi editörü · finans grubu")).toHaveLength(1)
    expect(
      within(knowledge).getByText("Bilgi editörü · finans grubu · knowledge.collections.manage kapsıyor")
    ).toBeInTheDocument()
    expect(within(screen.getByRole("region", { name: "Ses" })).getByText("Üye (doğrudan)")).toBeInTheDocument()
  })

  it("Kaynaklar: grup üzerinden kademe ve veren grup (YT3)", async () => {
    const user = userEvent.setup()
    const resources = [
      { kind: "assistant", id: "a1", name: "Bütçe", level: "edit", via: ["departman"] },
      { kind: "voice", id: "v1", name: "Ayşe'nin sesi", level: "use", via: ["departman/finans"] },
    ]
    renderTable(["platform.users.view", "platform.roles.view"], () => json(200, { ...ACCESS, resources }))
    await user.click(
      await within(await screen.findByRole("table")).findByRole("button", { name: "ayse@kurum.test kişisinin erişimi" })
    )
    const section = await screen.findByRole("region", { name: /Kaynaklar/ })
    expect(within(section).getByRole("link", { name: "Bütçe" })).toHaveAttribute("href", "/assistants/a1")
    expect(within(section).getByText("Düzenler")).toBeInTheDocument()
    expect(within(section).getByText("departman grubu üzerinden")).toBeInTheDocument()
    expect(within(section).getByText("Ayşe'nin sesi")).toBeInTheDocument()
  })

  it("roles.view yoksa Erişim düğmesi yok", async () => {
    renderTable(["platform.users.view"])
    await screen.findByRole("table")
    expect(screen.queryByRole("button", { name: /erişimi/ })).toBeNull()
  })

  it("hata Türkçe mesajla ve tekrar dene ile", async () => {
    const user = userEvent.setup()
    renderTable(["platform.users.view", "platform.roles.view"], () =>
      json(403, { error: { code: "forbidden", message: "x", request_id: "r" } })
    )
    await user.click(
      await within(await screen.findByRole("table")).findByRole("button", { name: "ayse@kurum.test kişisinin erişimi" })
    )
    expect(await screen.findByText("Bu işlem için yetkin yok. Kurum yöneticinden yetki iste.")).toBeInTheDocument()
    expect(screen.getByRole("button", { name: "Tekrar dene" })).toBeInTheDocument()
  })
})
