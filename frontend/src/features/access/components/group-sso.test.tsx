import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, describe, expect, it, vi } from "vitest"

import type { GroupSso } from "../types"
import { GroupSsoSection } from "./group-sso"

const GROUP = { name: "finans", parent: null, roles: [] }
const MAPPER = ["platform.sso.view", "platform.sso.groups", "platform.groups.manage", "platform.users.view"]

function stub(
  sso: GroupSso,
  put = vi.fn((body: { values: string[] }) => ({
    ...sso,
    values: body.values,
    max_values: 20,
    rules: [],
    max_conditions: 5,
  }))
) {
  const fetch = vi.fn((url: string, init?: RequestInit) => {
    expect(url).toBe("/api/settings/groups/finans/sso")
    const body = init?.method === "PUT" ? put(JSON.parse(String(init.body))) : sso
    return Promise.resolve(new Response(JSON.stringify(body), { headers: { "content-type": "application/json" } }))
  })
  vi.stubGlobal("fetch", fetch)
  return fetch
}

function wrap(ui: React.ReactNode) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } })
  return render(<QueryClientProvider client={client}>{ui}</QueryClientProvider>)
}

afterEach(() => vi.unstubAllGlobals())

describe("Grup › SSO eşlemesi (YT2 K7)", () => {
  it("canlı SSO yok: alan devre dışı, nedeni yazılı, kaydet yok", async () => {
    stub({ available: false, claim: null, values: [], max_values: 20, rules: [], max_conditions: 5 })
    wrap(<GroupSsoSection group={GROUP} actorPerms={MAPPER} missing={[]} />)
    const field = await screen.findByRole("textbox")
    expect(field).toBeDisabled()
    expect(screen.getByText(/Kurumun etkin SSO bağlantısı yok/)).toBeInTheDocument()
    expect(screen.queryByRole("button", { name: "Eşlemeyi kaydet" })).toBeNull()
  })

  it("satır başına değer, tekilleştirilip sıralı gönderilir; talep adı etikette", async () => {
    const put = vi.fn((body: { values: string[] }) => ({
      available: true,
      claim: "groups",
      values: body.values,
      max_values: 20,
      rules: [],
      max_conditions: 5,
    }))
    stub({ available: true, claim: "groups", values: ["Finans"], max_values: 20, rules: [], max_conditions: 5 }, put)
    const user = userEvent.setup()
    wrap(<GroupSsoSection group={GROUP} actorPerms={MAPPER} missing={[]} />)
    const field = await screen.findByLabelText("Sağlayıcının “groups” talebindeki değerler (satır başına bir)")
    expect(screen.getByRole("button", { name: "Eşlemeyi kaydet" })).toBeDisabled()
    await user.type(field, "\n abc-1 \nFinans\n")
    await user.click(screen.getByRole("button", { name: "Eşlemeyi kaydet" }))
    expect(put).toHaveBeenCalledWith({ values: ["Finans", "abc-1"] })
  })

  it("yetkisi olmayan ve grubun izinlerini taşımayan değiştiremez", async () => {
    stub({ available: true, claim: "groups", values: [], max_values: 20, rules: [], max_conditions: 5 })
    const { unmount } = wrap(<GroupSsoSection group={GROUP} actorPerms={["platform.sso.view"]} missing={[]} />)
    expect(await screen.findByRole("textbox")).toBeDisabled()
    expect(screen.getByText(/SSO grup eşlemesi ve grup yönetme yetkin olmalı/)).toBeInTheDocument()
    unmount()
    wrap(<GroupSsoSection group={GROUP} actorPerms={MAPPER} missing={["platform.sso.manage"]} />)
    expect(await screen.findByRole("textbox")).toBeDisabled()
    expect(screen.getByText(/SSO eşlemesini değiştiremezsin/)).toBeInTheDocument()
  })
})
