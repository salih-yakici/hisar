import { useState } from "react"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, describe, expect, it, vi } from "vitest"

import { tenantQueryOptions, type TenantMe } from "@/lib/tenant-limits/api"
import { GroupPicker } from "./group-picker"

function Harness({ max }: { max?: number }) {
  const [value, setValue] = useState<string[]>([])
  return <GroupPicker id="g" label="Kullananlar" value={value} onChange={setValue} max={max} />
}

const json = (body: unknown, status = 200) =>
  Promise.resolve(new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } }))

function wrap(groups: unknown, status = 200, { max = 2 as number | null, limits = {} } = {}) {
  vi.stubGlobal(
    "fetch",
    vi.fn((url: string) => (url.endsWith("/tenants/me") ? json({ limits }) : json(groups, status)))
  )
  const client = new QueryClient({ defaultOptions: { queries: { retry: false, staleTime: Infinity } } })
  // Kurum bilgisi önbellekte (Ayarlar › Kurum ile aynı anahtar): kısıt ilk çizimde hazır
  client.setQueryData(tenantQueryOptions.queryKey, { limits } as TenantMe)
  return render(
    <QueryClientProvider client={client}>
      <Harness max={max ?? undefined} />
    </QueryClientProvider>
  )
}

afterEach(() => vi.unstubAllGlobals())

describe("grup seçici (YT3)", () => {
  it("yol eklenir, çip kaldırılır; geçersiz yol ve sınır Türkçe uyarılır", async () => {
    wrap([
      { name: "departman", parent: null, roles: [] },
      { name: "departman/finans", parent: "departman", roles: [] },
    ])
    const user = userEvent.setup()
    const input = screen.getByLabelText("Kullananlar")
    await user.type(input, "departman/finans{Enter}")
    expect(screen.getByText("departman/finans")).toBeInTheDocument()
    await user.type(input, "Finans Ekibi{Enter}")
    expect(screen.getByRole("alert")).toHaveTextContent(/küçük harf/)
    await user.clear(input)
    await user.type(input, "ik{Enter}")
    expect(await screen.findByText(/Ayarlar › Gruplar'da olmayan grup: ik/)).toBeInTheDocument()
    await user.type(input, "hukuk{Enter}")
    expect(screen.getByRole("alert")).toHaveTextContent("En fazla 2 grup.")
    await user.click(screen.getByRole("button", { name: "“ik” grubunu çıkar" }))
    expect(screen.queryByText(/olmayan grup/)).toBeNull()
  })

  it("sınır verilmezse kurumun resource_groups_max kısıtı", async () => {
    wrap([], 200, { max: null, limits: { resource_groups_max: 1 } })
    const user = userEvent.setup()
    const input = screen.getByLabelText("Kullananlar")
    await user.type(input, "ik{Enter}")
    expect(screen.getByText("ik")).toBeInTheDocument()
    await user.type(input, "hukuk{Enter}")
    expect(screen.getByRole("alert")).toHaveTextContent("En fazla 1 grup.")
  })

  it("grup listesi okunamazsa (yetki yok) yol elle yazılır", async () => {
    wrap({ error: { code: "forbidden", message: "x", request_id: "r" } }, 403)
    const user = userEvent.setup()
    await user.type(screen.getByLabelText("Kullananlar"), "satis/istanbul")
    await user.click(screen.getByRole("button", { name: "Ekle" }))
    expect(screen.getByText("satis/istanbul")).toBeInTheDocument()
  })
})
