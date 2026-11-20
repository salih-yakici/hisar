import { useState } from "react"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, describe, expect, it, vi } from "vitest"

import { GroupPicker } from "./group-picker"

function Harness({ initial = [] as string[] }) {
  const [value, setValue] = useState(initial)
  return <GroupPicker id="g" label="Kullananlar" value={value} onChange={setValue} max={2} />
}

function wrap(groups: unknown, status = 200) {
  vi.stubGlobal(
    "fetch",
    vi.fn(() =>
      Promise.resolve(new Response(JSON.stringify(groups), { status, headers: { "content-type": "application/json" } }))
    )
  )
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={client}>
      <Harness />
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

  it("grup listesi okunamazsa (yetki yok) yol elle yazılır", async () => {
    wrap({ error: { code: "forbidden", message: "x", request_id: "r" } }, 403)
    const user = userEvent.setup()
    await user.type(screen.getByLabelText("Kullananlar"), "satis/istanbul")
    await user.click(screen.getByRole("button", { name: "Ekle" }))
    expect(screen.getByText("satis/istanbul")).toBeInTheDocument()
  })
})
