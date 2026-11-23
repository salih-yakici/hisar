import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { render, screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { toast } from "sonner"
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest"

import type { OpsCentralLexicon } from "../types"
import { CentralLexiconPanel } from "./central-lexicon-panel"

vi.mock("sonner", () => ({ toast: { success: vi.fn(), error: vi.fn() } }))

const json = (status: number, body: unknown) =>
  new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } })

const row = (term: string, reading: string, domain: OpsCentralLexicon["domain"], stem = false): OpsCentralLexicon => ({
  id: term,
  term,
  reading,
  case_sensitive: !stem,
  stem,
  domain,
  updated_by: "ops:a@hisar.test",
  updated_at: "2026-11-15T10:00:00Z",
})

const ROWS = [row("EFT", "E F T", "finance"), row("rica", "ridja", "word", true), row("Dr.", "doktor", "abbreviation")]

/** GET → liste, POST → verilen yanıt; gönderilen gövdeler döner. */
function withApi(post: () => Response = () => json(201, row("POS", "pos", "finance"))) {
  const fetch = vi.fn((_url: string, init?: RequestInit) =>
    Promise.resolve(init?.method === "POST" ? post() : json(200, ROWS))
  )
  vi.stubGlobal("fetch", fetch)
  return () =>
    fetch.mock.calls
      .filter((c) => c[1]?.method === "POST")
      .map((c) => JSON.parse((c[1] as RequestInit).body as string) as unknown)
}

function renderPanel() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={client}>
      <CentralLexiconPanel />
    </QueryClientProvider>
  )
}

// Switch (Radix) boyut gözlemcisi ister; jsdom'da yok
beforeEach(() =>
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe() {}
      unobserve() {}
      disconnect() {}
    }
  )
)
afterEach(() => vi.unstubAllGlobals())

describe("merkezi sözlük paneli", () => {
  it("listeler, ipuçlarını gösterir, arama ve alanla süzer", async () => {
    withApi()
    renderPanel()
    expect(await screen.findByText("ridja")).toBeInTheDocument()
    expect(screen.getByText(/c sesi için dj yaz/)).toBeInTheDocument()
    expect(screen.getByText("3 kayıt")).toBeInTheDocument()
    await userEvent.selectOptions(screen.getByLabelText("Alan", { selector: "select:not([id])" }), "finance")
    expect(screen.getByText("E F T")).toBeInTheDocument()
    expect(screen.queryByText("ridja")).not.toBeInTheDocument()
    await userEvent.type(screen.getByLabelText("Yazılış ya da okunuş ara"), "zzz")
    expect(screen.getByText("Aramaya uyan kayıt yok. Aramayı ya da alanı değiştir.")).toBeInTheDocument()
  })

  it("boş yazılışı göndermez, geçerli kaydı gövdesiyle gönderir, çakışmayı gösterir", async () => {
    const sent = withApi(() =>
      json(409, { error: { code: "central_term_exists", message: "Bu yazılış merkezi sözlükte zaten var" } })
    )
    renderPanel()
    await screen.findByText("ridja")
    await userEvent.click(screen.getByRole("button", { name: "Ekle" }))
    expect(await screen.findByText("Yazılışı gir.")).toBeInTheDocument()
    expect(sent()).toEqual([])
    await userEvent.type(screen.getByLabelText("Yazılış"), "POS")
    await userEvent.type(screen.getByLabelText("Okunuş"), "pos")
    await userEvent.click(screen.getByRole("button", { name: "Ekle" }))
    await waitFor(() =>
      expect(sent()).toEqual([
        { term: "POS", reading: "pos", case_sensitive: true, stem: false, domain: "abbreviation" },
      ])
    )
    expect(await screen.findByRole("alert")).toHaveTextContent("merkezi sözlükte zaten var")
    expect(screen.getByLabelText("Yazılış")).toHaveValue("POS")
  })

  it("başarılı eklemede bildirim çıkar ve form boşalır; hatada yazılan kalır", async () => {
    withApi()
    renderPanel()
    await screen.findByText("ridja")
    await userEvent.type(screen.getByLabelText("Yazılış"), "POS")
    await userEvent.type(screen.getByLabelText("Okunuş"), "pos")
    await userEvent.click(screen.getByRole("button", { name: "Ekle" }))
    await waitFor(() => expect(toast.success).toHaveBeenCalledWith("POS merkezi sözlüğe eklendi."))
    expect(screen.getByLabelText("Yazılış")).toHaveValue("")
  })
})
