import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, describe, expect, it, vi } from "vitest"

import type { GroupSso } from "../types"
import { GroupSsoSection } from "@/features/access/components/group-sso-section"

const GROUP = { name: "finans", parent: null, roles: [] }
const MAPPER = ["platform.sso.view", "platform.sso.groups", "platform.groups.manage", "platform.users.view"]

function stub(sso: GroupSso, put = vi.fn((body: { rules: unknown }) => ({ ...sso, rules: body.rules }))) {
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

const RULE = { conditions: [{ claim: "groups", value: "Finans" }] }

describe("Grup › SSO kuralı (YT2 K7, YT3 K5)", () => {
  it("canlı SSO yok: alanlar devre dışı, nedeni yazılı, kaydet yok", async () => {
    stub({ available: false, claim: null, values: ["Finans"], max_values: 20, rules: [RULE], max_conditions: 5 })
    wrap(<GroupSsoSection group={GROUP} actorPerms={MAPPER} missing={[]} />)
    expect(await screen.findByLabelText("Öznitelik")).toBeDisabled()
    expect(screen.getByText(/Kurumun etkin SSO bağlantısı yok/)).toBeInTheDocument()
    expect(screen.queryByRole("button", { name: "Kuralları kaydet" })).toBeNull()
  })

  it("VE koşulu ve VEYA kuralı eklenir; eşlemenin tamamı `rules` ile gider", async () => {
    const put = vi.fn((body: { rules: unknown }) => ({
      available: true,
      claim: "groups",
      values: ["Finans"],
      max_values: 20,
      rules: body.rules,
      max_conditions: 5,
    }))
    stub(
      { available: true, claim: "groups", values: ["Finans"], max_values: 20, rules: [RULE], max_conditions: 5 },
      put
    )
    const user = userEvent.setup()
    wrap(<GroupSsoSection group={GROUP} actorPerms={MAPPER} missing={[]} />)
    expect(await screen.findByText(/Onaylı grup talebi: groups/)).toBeInTheDocument()
    expect(screen.getByRole("button", { name: "Kuralları kaydet" })).toBeDisabled()
    await user.click(screen.getByRole("button", { name: "VE koşulu ekle" }))
    const claims = screen.getAllByLabelText("Öznitelik")
    const values = screen.getAllByLabelText("Değer")
    await user.clear(claims[1])
    await user.type(claims[1], "department")
    await user.click(screen.getByRole("button", { name: "Kuralları kaydet" }))
    expect(screen.getByText(/hem öznitelik hem değer/)).toBeInTheDocument()
    await user.type(values[1], "Satış*")
    await user.click(screen.getByRole("button", { name: "VEYA kuralı ekle" }))
    await user.type(screen.getAllByLabelText("Değer")[2], "IK")
    await user.click(screen.getByRole("button", { name: "Kuralları kaydet" }))
    expect(put).toHaveBeenCalledWith({
      rules: [
        {
          conditions: [
            { claim: "groups", value: "Finans" },
            { claim: "department", value: "Satış*" },
          ],
        },
        { conditions: [{ claim: "groups", value: "IK" }] },
      ],
    })
  })

  it("koşul sınırında VE koşulu eklenemez", async () => {
    stub({ available: true, claim: "groups", values: [], max_values: 1, rules: [RULE], max_conditions: 1 })
    wrap(<GroupSsoSection group={GROUP} actorPerms={MAPPER} missing={[]} />)
    expect(await screen.findByRole("button", { name: "VE koşulu ekle" })).toBeDisabled()
    expect(screen.getByRole("button", { name: "VEYA kuralı ekle" })).toBeDisabled()
  })

  it("yetkisi olmayan ve grubun izinlerini taşımayan değiştiremez", async () => {
    stub({ available: true, claim: "groups", values: [], max_values: 20, rules: [RULE], max_conditions: 5 })
    const { unmount } = wrap(<GroupSsoSection group={GROUP} actorPerms={["platform.sso.view"]} missing={[]} />)
    expect(await screen.findByLabelText("Öznitelik")).toBeDisabled()
    expect(screen.getByText(/SSO grup eşlemesi ve grup yönetme yetkin olmalı/)).toBeInTheDocument()
    unmount()
    wrap(<GroupSsoSection group={GROUP} actorPerms={MAPPER} missing={["platform.sso.manage"]} />)
    expect(await screen.findByLabelText("Öznitelik")).toBeDisabled()
    expect(screen.getByText(/SSO eşlemesini değiştiremezsin/)).toBeInTheDocument()
  })
})
