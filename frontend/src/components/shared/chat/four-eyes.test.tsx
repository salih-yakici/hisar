import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, describe, expect, it, vi } from "vitest"

import { ActionApproval } from "./action-approval"

const action = {
  id: "a1",
  connection: "Atlassian Cloud",
  tool: "createJiraIssue",
  arguments: { projectKey: "SCRUM", summary: "CVE acil yama" },
  expires_at: new Date(Date.now() + 24 * 3600_000).toISOString(),
  four_eyes: true,
}
const json = (body: unknown) =>
  Promise.resolve(new Response(JSON.stringify(body), { status: 200, headers: { "Content-Type": "application/json" } }))

function renderCard(onDecide = vi.fn(), autoResume = false) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } })
  render(
    <QueryClientProvider client={client}>
      <ActionApproval action={action} onDecide={onDecide} autoResume={autoResume} />
    </QueryClientProvider>
  )
  return onDecide
}

afterEach(() => vi.unstubAllGlobals())

describe("Dört gözlü onay kartı (KK-B)", () => {
  it("ikinci onaya notla gönderir; düzenle yok; onaylanınca Çalıştır kararı verir", async () => {
    let state: Record<string, unknown> = { state: "none", approvers: ["mehmet@kurgu.test"] }
    const fetch = vi.fn((_url: string, init?: RequestInit) => {
      if (init?.method === "POST") state = { state: "pending", approvers: ["mehmet@kurgu.test"], request_id: "r1" }
      return json(state)
    })
    vi.stubGlobal("fetch", fetch)
    const user = userEvent.setup()
    const onDecide = renderCard()
    expect(await screen.findByText(/Onaylayabilecekler: mehmet@kurgu.test/)).toBeInTheDocument()
    expect(screen.queryByRole("button", { name: /Düzenle/ })).toBeNull()
    await user.click(screen.getByRole("button", { name: /İkinci onaya gönder/ }))
    await user.type(screen.getByLabelText(/Onaylayana not/), "Bugün kapanmalı")
    await user.click(screen.getByRole("button", { name: /^Gönder$/ }))
    expect(await screen.findByText(/İkinci onay bekleniyor/)).toBeInTheDocument()
    const post = fetch.mock.calls.find(([, init]) => init?.method === "POST")
    expect(JSON.parse(String(post?.[1]?.body))).toEqual({ note: "Bugün kapanmalı" })
    expect(screen.queryByRole("button", { name: /Çalıştır/ })).toBeNull()

    vi.stubGlobal(
      "fetch",
      vi.fn(() => json({ state: "approved", approvers: [], decided_by: "mehmet@kurgu.test" }))
    )
    const second = renderCard(vi.fn())
    await user.click((await screen.findAllByRole("button", { name: /Çalıştır/ }))[0])
    expect(second).toHaveBeenCalledWith("approve")
    expect(onDecide).not.toHaveBeenCalled()
  })

  it("reddedilince gerekçe görünür ve yeniden gönderilebilir", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(() => json({ state: "rejected", approvers: ["m@x"], decided_by: "m@x", note: "Önce CAB" }))
    )
    renderCard()
    expect(await screen.findByText(/m@x reddetti: Önce CAB/)).toBeInTheDocument()
    expect(screen.getByRole("button", { name: /İkinci onaya gönder/ })).toBeInTheDocument()
  })

  it("görevde onaydan sonra kart çıkmaza girmez: bilgi, Çalıştır ve Vazgeç (KDT)", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(() => json({ state: "approved", approvers: [], decided_by: "m@x" }))
    )
    const user = userEvent.setup()
    const onDecide = renderCard(vi.fn(), true)
    expect(await screen.findByRole("status")).toHaveTextContent(
      "m@x onayladı; görev kendiliğinden sürer. Birkaç dakika sonra bu kart hâlâ buradaysa Çalıştır'a bas."
    )
    await user.click(screen.getByRole("button", { name: "Çalıştır" }))
    expect(onDecide).toHaveBeenLastCalledWith("approve")
    await user.click(screen.getByRole("button", { name: "Vazgeç" }))
    expect(onDecide).toHaveBeenLastCalledWith("reject")
  })
})
