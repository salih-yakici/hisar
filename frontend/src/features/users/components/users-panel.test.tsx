import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { render, screen, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, describe, expect, it, vi } from "vitest"

import { roleValues } from "@/lib/api-types.gen"
import { enumMap } from "@/lib/enum-map"
import { ROLE_INFO } from "@/lib/roles"
import type { Role, User } from "../types"
import { UsersPanel } from "./users-panel"

const USERS: User[] = [
  { id: "00000000-0000-0000-0000-000000000001", email: "sahip@kurum.test", role: "owner", groups: [], permissions: [] },
  {
    id: "00000000-0000-0000-0000-000000000002",
    email: "yonetici@kurum.test",
    role: "admin",
    groups: ["finans"],
    permissions: [],
  },
  {
    id: "00000000-0000-0000-0000-000000000003",
    email: "uye@kurum.test",
    role: "member",
    groups: ["ik", "finans"],
    permissions: [],
  },
]

function json(status: number, body: unknown) {
  return new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } })
}

function stubApi(write: (init: RequestInit, url: string) => Response = () => json(200, {})) {
  const fetch = vi.fn((url: string, init?: RequestInit) =>
    Promise.resolve(!init?.method || init.method === "GET" ? json(200, USERS) : write(init, url))
  )
  vi.stubGlobal("fetch", fetch)
  return fetch
}

// İşlemi yapanın izinleri (rol adı değil, YT): sistem rollerinin varsayılanı
const PERMS = enumMap(roleValues)<string[]>({
  owner: ["platform.users.view", "platform.users.manage", "platform.users.owner"],
  admin: ["platform.users.view", "platform.users.manage"],
  member: [],
})

function renderPanel(role: Role, email: string) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } })
  return render(
    <QueryClientProvider client={client}>
      <UsersPanel actorPerms={PERMS[role]} actorEmail={email} />
    </QueryClientProvider>
  )
}

/** jsdom CSS uygulamaz: masaüstü tablo ve mobil liste birlikte çizilir; tabloya kapsanır. */
const row = async (email: string) =>
  within(await screen.findByRole("table"))
    .getByText(email)
    .closest("tr")!

afterEach(() => vi.unstubAllGlobals())

describe("Kullanıcılar", () => {
  it("yönetici: sahibi düzenleyemez, kendini çıkaramaz, üyeyi yönetir", async () => {
    stubApi()
    renderPanel("admin", "yonetici@kurum.test")
    const owner = await row("sahip@kurum.test")
    expect(within(owner).queryByRole("button")).toBeNull()
    const self = await row("yonetici@kurum.test")
    expect(within(self).getByText("Sen")).toBeInTheDocument()
    expect(within(self).getByRole("button", { name: /düzenle/ })).toBeInTheDocument()
    expect(within(self).queryByRole("button", { name: /çıkar/ })).toBeNull()
    const member = await row("uye@kurum.test")
    expect(within(member).getByRole("button", { name: "uye@kurum.test kişisini kurumdan çıkar" })).toBeInTheDocument()
  })

  it("rol etiketi lib/roles.ts'ten: her satır kendi rolünün ROLE_INFO etiketini gösterir", async () => {
    stubApi()
    renderPanel("owner", "sahip@kurum.test")
    for (const u of USERS) expect(within(await row(u.email)).getByText(ROLE_INFO[u.role].label)).toBeInTheDocument()
  })

  it("üye: davet ve işlem butonu görmez", async () => {
    stubApi()
    renderPanel("member", "uye@kurum.test")
    await screen.findByRole("table")
    expect(screen.queryByRole("button")).toBeNull()
  })

  it("davet: yönetici sahip rolünü seçemez; gruplar küçültülür; user_exists e-posta alanına düşer", async () => {
    const fetch = stubApi(() => json(409, { error: { code: "user_exists", message: "x", request_id: "r" } }))
    const user = userEvent.setup()
    renderPanel("admin", "yonetici@kurum.test")
    await user.click(await screen.findByRole("button", { name: "Kişi davet et" }))

    const roles = within(screen.getByLabelText("Rol"))
      .getAllByRole("option")
      .map((o) => o.textContent)
    expect(roles).toEqual(["Üye", "Yönetici"])

    await user.type(screen.getByLabelText("E-posta"), "yeni@kurum.test")
    await user.type(screen.getByLabelText("Gruplar"), "Finans, ik")
    await user.click(screen.getByRole("button", { name: "Davet et" }))

    expect(await screen.findByLabelText("E-posta")).toHaveAttribute("aria-invalid", "true")
    const post = fetch.mock.calls.find(([, init]) => init?.method === "POST")!
    expect(JSON.parse(post[1]!.body as string)).toEqual({
      email: "yeni@kurum.test",
      role: "member",
      groups: ["finans", "ik"],
    })
  })

  it("düzenleme: last_owner rol alanına düşer, diyalog açık kalır", async () => {
    const fetch = stubApi(() => json(409, { error: { code: "last_owner", message: "x", request_id: "r" } }))
    const user = userEvent.setup()
    renderPanel("owner", "sahip@kurum.test")
    const self = await row("sahip@kurum.test")
    await user.click(within(self).getByRole("button", { name: /düzenle/ }))
    await user.selectOptions(screen.getByLabelText("Rol"), "admin")
    await user.click(screen.getByRole("button", { name: "Kaydet" }))

    expect(await screen.findByLabelText("Rol")).toHaveAttribute("aria-invalid", "true")
    const patch = fetch.mock.calls.find(([, init]) => init?.method === "PATCH")!
    expect(patch[0]).toBe("/api/users/00000000-0000-0000-0000-000000000001")
  })
})
