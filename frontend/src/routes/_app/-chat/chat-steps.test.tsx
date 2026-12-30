/** Sohbet › eski cevabın adımları (KAY Kabul 2): sayı ve süre konuşmayla, adımlar tıklanınca gelir. */
import { screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest"

import { PENDING, apiError, renderRoute } from "@/test/app-router"
import { chatStep } from "@/test/fixtures/chat"
import { detail, MEMBER, routes, stubChat, X } from "./chat-resume.fixture"

const STEPS = `/conversations/${X}/messages/2/steps`
const PAGE = `/chat?assistant=general&conversation=${X}`
const NOTE = "Yalnız sen görürsün. Konuşmayı silince adımlar da silinir."

/** Cevabı verilen adım sayısı ve süresiyle saklanmış konuşma */
const saved = (over: object) => {
  const d = detail(X, "İzin")
  return { ...d, messages: d.messages.map((m) => (m.role === "assistant" ? { ...m, ...over } : m)) }
}
const open = async (steps: unknown, over: object = { step_count: 2, steps_ms: 41000 }) => {
  const asked = vi.fn(() => steps)
  stubChat(routes({ [`/conversations/${X}`]: saved(over), [STEPS]: asked as never }))
  await renderRoute(PAGE, MEMBER)
  await screen.findByText("İzin cevabı")
  return asked
}
const toggle = () => screen.getByRole("button", { name: "2 adım · 41 sn" })

beforeEach(() => sessionStorage.clear())
afterEach(() => vi.unstubAllGlobals())

describe("Sohbet › eski cevabın adımları", () => {
  it("dolu: tıklanınca bir kez istenir, satırlar ve not görünür; kapanır", async () => {
    const asked = await open([
      chatStep({ tool: "web_search", arguments: { query: "KVKK" }, count: 8, duration_ms: 1900 }),
      chatStep({ tool: "mcp:Jira/create", ok: false, error: "auth_required" }),
    ])
    expect(toggle()).toHaveAttribute("aria-expanded", "false")
    expect(asked).not.toHaveBeenCalled()
    await userEvent.click(toggle())
    const list = await screen.findByRole("list", { name: "Adımlar" })
    expect(within(list).getByText("KVKK")).toBeInTheDocument()
    expect(within(list).getByText("8 kayıt")).toBeInTheDocument()
    expect(screen.getByText(NOTE)).toBeInTheDocument()
    // Bağlı sistem uyarısı ve hesap bağlama düğmesi yalnız canlı cevapta
    expect(screen.queryByText(/Cevap bu sistemin verisi olmadan/)).not.toBeInTheDocument()
    expect(screen.queryByRole("button", { name: /hesabını bağla/ })).not.toBeInTheDocument()
    await userEvent.click(toggle())
    expect(screen.queryByText("KVKK")).not.toBeInTheDocument()
    await userEvent.click(toggle())
    expect(await screen.findByText("KVKK")).toBeInTheDocument()
    expect(asked).toHaveBeenCalledTimes(1)
  })

  it("adımı saklanmamış eski cevapta satır yok", async () => {
    await open([], { step_count: null, steps_ms: null })
    expect(screen.queryByRole("button", { name: /adım/ })).not.toBeInTheDocument()
  })

  it("yükleniyor: iskelet", async () => {
    await open(PENDING)
    await userEvent.click(toggle())
    expect(await screen.findByText("Yükleniyor…")).toBeInTheDocument()
    expect(screen.queryByText(NOTE)).not.toBeInTheDocument()
  })

  it("hata: ileti ve tekrar dene, cevap yerinde durur", async () => {
    let fail = true
    const asked = await open(PENDING)
    asked.mockImplementation(() => (fail ? apiError(404, "not_found") : [chatStep({ tool: "current_time" })]))
    await userEvent.click(toggle())
    const alert = await screen.findByRole("alert")
    expect(screen.getByText("İzin cevabı")).toBeInTheDocument()
    fail = false
    await userEvent.click(within(alert).getByRole("button", { name: "Tekrar dene" }))
    await waitFor(() => expect(screen.getByText("Saate baktı")).toBeInTheDocument())
  })

  it("boş: kayıt boş geldiyse söyler", async () => {
    await open([])
    await userEvent.click(toggle())
    expect(await screen.findByText("Gösterilecek adım yok.")).toBeInTheDocument()
  })
})
