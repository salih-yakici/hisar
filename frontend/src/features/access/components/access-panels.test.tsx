import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { createMemoryHistory, createRootRoute, createRouter, RouterProvider } from "@tanstack/react-router"
import { render, screen, within, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, describe, expect, it, vi } from "vitest"

import type { PermissionInfo, Group, TenantRole, User } from "../types"
import { GroupsPanel } from "./groups-panel"
import { RolesPanel } from "./roles-panel"

const CATALOG: PermissionInfo[] = [
  { name: "knowledge.collections.view", module: "knowledge", description: "x", system_roles: ["owner"] },
  { name: "knowledge.collections.manage", module: "knowledge", description: "x", system_roles: ["owner"] },
  { name: "voice.use", module: "voice", description: "x", system_roles: ["owner"] },
]
const ROLES: TenantRole[] = [
  { key: "owner", name: "rol:owner", display_name: "", description: "", system: true, permissions: ["voice.use"] },
  {
    key: "editor",
    name: "rol:k-editor",
    display_name: "Bilgi editörü",
    description: "Koleksiyonları yönetir",
    system: false,
    permissions: ["knowledge.collections.manage"],
  },
]
const USERS: User[] = [
  { id: "00000000-0000-0000-0000-000000000001", email: "ben@kurum.test", role: "owner", groups: [], permissions: [] },
  { id: "00000000-0000-0000-0000-000000000002", email: "ayse@kurum.test", role: "member", groups: [], permissions: [] },
]
const GROUPS: Group[] = [{ name: "finans", parent: null, roles: ["editor"] }]
let LIMITS: Record<string, number> = {}

function json(status: number, body: unknown) {
  return new Response(status === 204 ? null : JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json" },
  })
}
const apiError = (status: number, code: string, details: { field: string; issue: string }[] = []) =>
  json(status, { error: { code, message: "x", request_id: "r", details } })

function stubApi(write: (url: string, init: RequestInit) => Response = () => json(200, {})) {
  const fetch = vi.fn((url: string, init?: RequestInit) => {
    if (init?.method && init.method !== "GET") return Promise.resolve(write(url, init))
    if (url.endsWith("/settings/permissions")) return Promise.resolve(json(200, CATALOG))
    if (url.endsWith("/settings/roles")) return Promise.resolve(json(200, ROLES))
    if (url.includes("/assignments")) return Promise.resolve(json(200, { users: [USERS[1]], groups: ["finans"] }))
    if (url.endsWith("/settings/groups")) return Promise.resolve(json(200, GROUPS))
    if (url.endsWith("/tenants/me")) return Promise.resolve(json(200, { limits: LIMITS }))
    if (url.endsWith("/members")) return Promise.resolve(json(200, []))
    if (url.endsWith("/users")) return Promise.resolve(json(200, USERS))
    return Promise.resolve(json(404, {}))
  })
  vi.stubGlobal("fetch", fetch)
  return fetch
}

/** Silme penceresi kaynak ekranlarına bağlantı verir (YT3): yönlendirici bağlamı gerekir. */
function wrap(ui: React.ReactNode) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } })
  const router = createRouter({
    routeTree: createRootRoute({ component: () => ui }),
    history: createMemoryHistory({ initialEntries: ["/"] }),
  })
  return render(
    <QueryClientProvider client={client}>
      <RouterProvider router={router} />
    </QueryClientProvider>
  )
}

const VIEWER = ["platform.roles.view", "platform.users.view"]
// Sahip, ama koleksiyon yönetme iznini taşımıyor: o izin devre dışı ve gerekçeli olmalı
const MANAGER = [...VIEWER, "platform.roles.manage", "platform.users.manage", "knowledge.collections.view", "voice.use"]

afterEach(() => vi.unstubAllGlobals())

describe("Ayarlar › Roller", () => {
  it("salt okur: liste ve kilitli sistem rolü görünür; oluşturma, düzenleme, silme yok", async () => {
    stubApi()
    wrap(<RolesPanel actorPerms={VIEWER} actorEmail="ben@kurum.test" />)
    const table = await screen.findByRole("table")
    expect(within(table).getByText("Sahip")).toBeInTheDocument()
    expect(within(table).getAllByText("Sistem rolü").length).toBe(1)
    expect(await within(table).findByText("1 kişi, 1 grup")).toBeInTheDocument()
    expect(screen.getByText("Rolleri yalnızca görüntüleyebilirsin.")).toBeInTheDocument()
    expect(screen.queryByRole("button", { name: "Rol oluştur" })).toBeNull()
    expect(within(table).queryByRole("button", { name: /düzenle/ })).toBeNull()
    expect(within(table).queryByRole("button", { name: /sil$/ })).toBeNull()
    expect(within(table).getByRole("button", { name: "“Bilgi editörü” rolünün izinlerini gör" })).toBeInTheDocument()
  })

  it("oluşturma: taşınmayan izin devre dışı ve gerekçeli; role_exists anahtar alanına düşer", async () => {
    const fetch = stubApi(() => apiError(409, "role_exists"))
    const user = userEvent.setup()
    wrap(<RolesPanel actorPerms={MANAGER} actorEmail="ben@kurum.test" />)
    await user.click((await screen.findAllByRole("button", { name: "Rol oluştur" }))[0]!)

    const manage = await screen.findByRole("checkbox", { name: /Koleksiyon oluştur/ })
    expect(manage).toBeDisabled()
    expect(manage).toHaveAccessibleDescription("Bu izin sende yok; role koyamaz ya da rolden çıkaramazsın.")
    expect(screen.getByRole("checkbox", { name: /Koleksiyonları ve dokümanları gör/ })).toBeEnabled()

    await user.type(screen.getByLabelText("Ad"), "Bilgi Okur")
    expect(screen.getByLabelText("Anahtar")).toHaveValue("bilgi-okur")
    await user.click(screen.getByRole("checkbox", { name: /Koleksiyonları ve dokümanları gör/ }))
    await user.click(screen.getByRole("button", { name: "Rolü oluştur" }))

    expect(await screen.findByLabelText("Anahtar")).toHaveAttribute("aria-invalid", "true")
    expect(screen.getByText(/Bu anahtarla bir rol zaten var/)).toBeInTheDocument()
    const post = fetch.mock.calls.find(([, init]) => init?.method === "POST")!
    expect(JSON.parse(post[1]!.body as string)).toEqual({
      key: "bilgi-okur",
      display_name: "Bilgi Okur",
      description: "",
      permissions: ["knowledge.collections.view"],
    })
  })

  it("arama izinleri süzer (Türkçe harf duyarsız)", async () => {
    stubApi()
    const user = userEvent.setup()
    wrap(<RolesPanel actorPerms={MANAGER} actorEmail="ben@kurum.test" />)
    await user.click((await screen.findAllByRole("button", { name: "Rol oluştur" }))[0]!)
    await user.type(await screen.findByRole("searchbox", { name: "İzinlerde ara" }), "SES")
    expect(screen.getAllByRole("checkbox")).toHaveLength(1)
  })
})

describe("Ayarlar › Gruplar", () => {
  it("kullanımdaki grup: sayılar gösterilir, ikinci onay force ile siler; ACL'deki grup için ne yapılacağı söylenir", async () => {
    let calls = 0
    const fetch = stubApi((url) => {
      calls += 1
      if (calls === 1)
        return apiError(409, "group_in_use", [
          { field: "members", issue: "3" },
          { field: "roles", issue: "1" },
          { field: "projects", issue: "3" },
        ])
      return url.includes("force=true") ? json(204, null) : apiError(409, "group_sole_access")
    })
    const user = userEvent.setup()
    wrap(<GroupsPanel actorPerms={[...VIEWER, "platform.groups.manage"]} actorEmail="ben@kurum.test" />)
    const table = await screen.findByRole("table")
    await user.click(within(table).getByRole("button", { name: "“finans” grubunu sil" }))
    await user.click(screen.getByRole("button", { name: "Grubu sil" }))
    expect(await screen.findByText("Grup ağacı kullanılıyor:")).toBeInTheDocument()
    expect(screen.getByText("3 üye")).toBeInTheDocument()
    expect(screen.getByText("1 rol")).toBeInTheDocument()
    // Proje yalnızca sayıyla: adı yöneticiye gösterilmez (PPY)
    expect(screen.getByText("3 proje")).toBeInTheDocument()
    expect(screen.getByText(/paylaşılan projelerin paylaşımı da kalkar/)).toBeInTheDocument()
    await user.click(screen.getByRole("button", { name: "Yine de sil" }))
    const deletes = fetch.mock.calls.filter(([, init]) => init?.method === "DELETE").map(([url]) => url)
    expect(deletes).toEqual(["/api/settings/groups/finans", "/api/settings/groups/finans?force=true"])
  })

  it("kaynağın tek erişim grubu silinmez: Türkçe yönlendirme, sil düğmesi yok", async () => {
    stubApi(() =>
      apiError(409, "group_sole_access", [
        { field: "assistants", issue: "2" },
        { field: "collections", issue: "0" },
      ])
    )
    const user = userEvent.setup()
    wrap(<GroupsPanel actorPerms={[...VIEWER, "platform.groups.manage"]} actorEmail="ben@kurum.test" />)
    await user.click(within(await screen.findByRole("table")).getByRole("button", { name: "“finans” grubunu sil" }))
    await user.click(screen.getByRole("button", { name: "Grubu sil" }))
    expect(await screen.findByText(/kaynak kurumdaki herkese açılır/)).toBeInTheDocument()
    expect(screen.getByText("2 asistan")).toBeInTheDocument()
    expect(screen.queryByText(/koleksiyon$/)).toBeNull() // sıfır sayılar yazılmaz
    expect(screen.getByRole("link", { name: "Asistanlara git" })).toHaveAttribute("href", "/assistants")
    expect(screen.queryByRole("button", { name: /sil$/i })).toBeNull()
  })

  it("ağaç: alt grup girintili, alt grup açma üst yolu gönderir", async () => {
    const fetch = stubApi(() => json(201, { name: "finans/butce", parent: "finans", roles: [] }))
    GROUPS.push({ name: "finans/muhasebe", parent: "finans", roles: [] })
    try {
      const user = userEvent.setup()
      wrap(<GroupsPanel actorPerms={[...VIEWER, "platform.groups.manage"]} actorEmail="ben@kurum.test" />)
      const table = await screen.findByRole("table")
      expect(within(table).getByText("muhasebe")).toBeInTheDocument()
      await user.click(within(table).getByRole("button", { name: "“finans” altında grup aç" }))
      expect(await screen.findByRole("heading", { name: "“finans” altında grup aç" })).toBeInTheDocument()
      await user.type(screen.getByLabelText("Ad"), "butce")
      await user.click(screen.getByRole("button", { name: "Grubu aç" }))
      // gönderim zodResolver doğrulamasından sonra (eşzamansız): istek gelene kadar bekle
      await waitFor(() => expect(fetch.mock.calls.some(([, init]) => init?.method === "POST")).toBe(true))
      const post = fetch.mock.calls.find(([, init]) => init?.method === "POST")
      expect(JSON.parse(String(post?.[1]?.body))).toEqual({ name: "butce", parent: "finans" })
    } finally {
      GROUPS.pop()
    }
  })

  it("derinlik kurumun kısıtından: en alt düzeydeki gruba alt grup açılmaz, sınır söylenir", async () => {
    stubApi()
    GROUPS.push({ name: "finans/muhasebe", parent: "finans", roles: [] })
    LIMITS = { group_depth_max: 2 }
    try {
      wrap(<GroupsPanel actorPerms={[...VIEWER, "platform.groups.manage"]} actorEmail="ben@kurum.test" />)
      const table = await screen.findByRole("table")
      expect(await screen.findByText(/Grup ağacı en çok 2 düzey/)).toBeInTheDocument()
      expect(within(table).getByRole("button", { name: "“finans” altında grup aç" })).toBeInTheDocument()
      expect(within(table).queryByRole("button", { name: "“finans/muhasebe” altında grup aç" })).toBeNull()
    } finally {
      GROUPS.pop()
      LIMITS = {}
    }
  })

  it("yönetme izni olmayan: grup açamaz, silemez", async () => {
    stubApi()
    wrap(<GroupsPanel actorPerms={VIEWER} actorEmail="ben@kurum.test" />)
    const table = await screen.findByRole("table")
    expect(within(table).getByText("Bilgi editörü")).toBeInTheDocument()
    expect(screen.queryByRole("button", { name: "Grup aç" })).toBeNull()
    expect(within(table).queryByRole("button", { name: /grubunu sil/ })).toBeNull()
  })
})
