import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { render, screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest"

import { SessionOwnerProvider, asString, useSessionState } from "@/lib/session-state"
import { useLogout } from "./use-logout"

const AYSE = "t1/ayse@example.com"
const MEHMET = "t1/mehmet@example.com"

function Screen() {
  const [draft, setDraft] = useSessionState("draft:chat", "", asString)
  const logout = useLogout()
  return (
    <>
      <input aria-label="Mesaj" value={draft} onChange={(e) => setDraft(e.target.value)} />
      <button onClick={() => logout.mutate()}>Çıkış</button>
    </>
  )
}

function renderAs(owner: string) {
  const client = new QueryClient({ defaultOptions: { mutations: { retry: false } } })
  return render(
    <QueryClientProvider client={client}>
      <SessionOwnerProvider owner={owner}>
        <Screen />
      </SessionOwnerProvider>
    </QueryClientProvider>
  )
}

beforeEach(() => {
  sessionStorage.clear()
  const body = JSON.stringify({ logout_url: `${window.location.origin}/#signed-out` })
  vi.stubGlobal(
    "fetch",
    vi
      .fn()
      .mockImplementation(() =>
        Promise.resolve(new Response(body, { status: 200, headers: { "content-type": "application/json" } }))
      )
  )
})

afterEach(() => vi.unstubAllGlobals())

describe("useLogout", () => {
  it("çıkış → aynı sekmede başka kullanıcı girişinde gönderilmemiş mesaj yok", async () => {
    const user = userEvent.setup()
    const view = renderAs(AYSE)
    await user.type(screen.getByLabelText("Mesaj"), "maaş bordrosu")
    await user.click(screen.getByRole("button", { name: "Çıkış" }))
    await waitFor(() => expect(window.location.hash).toBe("#signed-out"))
    expect(sessionStorage.length).toBe(0)
    view.unmount()
    renderAs(MEHMET)
    expect(screen.getByLabelText("Mesaj")).toHaveValue("")
  })
})
