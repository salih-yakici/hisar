/** Genel sohbette kişinin düşünme seviyesi (GDS Kabul 1–4): seçenekler modelden, kurumun seçimi başta, kayıt ve
 * kaydedilemeyince eski seçime dönüş. */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { render, screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, describe, expect, it, vi } from "vitest"

import type { ReasoningEffort } from "@/lib/models/reasoning"
import { apiError, PENDING, stubApi } from "@/test/app-router"
import { ReasoningPicker } from "./reasoning-picker"

const PREFS = "/chat-preferences"
const STRONG = {
  role: "strong",
  name: "hisar-qwen4-35b-a3b",
  context: 65536,
  reasoning: { levels: ["none", "low", "high", "xhigh"], default: "none", suggested: "high" },
}
const PLAIN = { role: "strong", name: "hisar-qwen2.5-14b", context: 32768 }
const UNSUPPORTED = {
  status: 422,
  body: {
    error: {
      code: "validation_error",
      message: "x",
      request_id: "r",
      details: [{ field: "reasoning_effort", issue: "unsupported" }],
    },
  },
}

/** `saved`: ilk okuma; sonraki istekler (kayıt) sırayla `replies`'ten. */
function setup({
  saved = null,
  org = null,
  models = [STRONG],
  replies = [],
}: {
  saved?: unknown
  org?: ReasoningEffort | null
  models?: unknown
  replies?: unknown[]
} = {}) {
  const queue = [typeof saved === "string" || saved === null ? { reasoning_effort: saved } : saved, ...replies]
  const fetch = stubApi({ "/models": models, [PREFS]: () => queue.shift() ?? PENDING })
  const client = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } })
  render(
    <QueryClientProvider client={client}>
      <ReasoningPicker orgEffort={org} />
    </QueryClientProvider>
  )
  const calls = () => fetch.mock.calls as unknown as [string, RequestInit | undefined][]
  const puts = () =>
    calls()
      .filter(([, init]) => init?.method === "PUT")
      .map(([, init]) => JSON.parse(String(init?.body)) as unknown)
  return { calls, puts }
}
const button = (level: string) => screen.findByRole("button", { name: `Düşünme: ${level}` })
const pick = async (level: string) => userEvent.click(await screen.findByRole("menuitemradio", { name: level }))

afterEach(() => vi.unstubAllGlobals())

describe("Düşünme seçici › seçenekler", () => {
  it("başta kurumun seçimi, ardından modelin seviyeleri; seçilmemişse kurumunki işaretli", async () => {
    setup({ org: "low" })
    const trigger = await button("Kurumun seçimi (Düşük)")
    expect(trigger).toHaveTextContent("Düşünme")
    expect(trigger).toHaveTextContent("Düşük")
    await userEvent.click(trigger)
    const menu = await screen.findByRole("menu")
    expect(menu).toHaveAccessibleDescription("Yüksek seviye daha uzun sürer ve daha çok jeton harcar.")
    const items = within(menu).getAllByRole("menuitemradio")
    expect(items.map((i) => i.textContent)).toEqual([
      "Kurumun seçimi (Düşük)",
      "Kapalı",
      "Düşük",
      "Yüksek",
      "Çok yüksek",
    ])
    expect(items.map((i) => i.getAttribute("aria-checked"))).toEqual(["true", "false", "false", "false", "false"])
  })

  it("kurum seçmemişse modelin varsayılanı adıyla", async () => {
    setup({ org: null })
    expect(await button("Kurumun seçimi (Kapalı)")).toBeInTheDocument()
  })

  it("kurumun seviyesi modelde yoksa modelin varsayılanı", async () => {
    setup({ org: "medium" })
    expect(await button("Kurumun seçimi (Kapalı)")).toBeInTheDocument()
  })

  it("kişinin seçimi modelin listesinden çıktıysa kurumun seçimi görünür (Kabul 3)", async () => {
    setup({ saved: "max", org: "high" })
    expect(await button("Kurumun seçimi (Yüksek)")).toBeInTheDocument()
  })

  it("yeteneği olmayan modelde görünmez, tercih istenmez", async () => {
    const { calls } = setup({ models: [PLAIN] })
    await waitFor(() => expect(calls()).toHaveLength(1))
    await new Promise((resolve) => setTimeout(resolve))
    expect(screen.queryByRole("button")).toBeNull()
    expect(calls().map(([url]) => url)).toEqual(["/api/models"])
  })

  it("tercih okunamazsa neden ve tekrar dene; sonra seçici gelir", async () => {
    setup({ saved: apiError(500, "internal"), replies: [{ reasoning_effort: "high" }] })
    expect(await screen.findByRole("alert")).toBeInTheDocument()
    await userEvent.click(screen.getByRole("button", { name: "Tekrar dene" }))
    expect(await button("Yüksek")).toBeInTheDocument()
  })
})

describe("Düşünme seçici › kayıt", () => {
  it("seçim hemen görünür ve kaydedilir; kurumun seçimi null gönderir", async () => {
    const { puts } = setup({ replies: [{ reasoning_effort: "high" }, { reasoning_effort: null }] })
    await userEvent.click(await button("Kurumun seçimi (Kapalı)"))
    await pick("Yüksek")
    expect(await button("Yüksek")).toHaveFocus()
    await userEvent.click(await button("Yüksek"))
    await pick("Kurumun seçimi (Kapalı)")
    expect(await button("Kurumun seçimi (Kapalı)")).toBeInTheDocument()
    await waitFor(() => expect(puts()).toEqual([{ reasoning_effort: "high" }, { reasoning_effort: null }]))
  })

  it("aynı seçim yeniden kaydedilmez", async () => {
    const { puts } = setup({ saved: "low" })
    await userEvent.click(await button("Düşük"))
    await pick("Düşük")
    expect(puts()).toEqual([])
  })

  it("klavye: Enter açar, ↓ gezinir, Enter seçer; Esc kapatır ve pencereye ulaşmaz", async () => {
    const { puts } = setup({ replies: [{ reasoning_effort: "none" }] })
    const trigger = await button("Kurumun seçimi (Kapalı)")
    const onWindow = vi.fn()
    window.addEventListener("keydown", onWindow)
    trigger.focus()
    await userEvent.keyboard("{Enter}")
    await screen.findByRole("menu")
    onWindow.mockClear()
    await userEvent.keyboard("{Escape}")
    window.removeEventListener("keydown", onWindow)
    expect(onWindow).not.toHaveBeenCalled()
    await waitFor(() => expect(screen.queryByRole("menu")).toBeNull())
    expect(trigger).toHaveFocus()
    await userEvent.keyboard("{Enter}")
    await screen.findByRole("menu")
    await userEvent.keyboard("{ArrowDown}{Enter}")
    await waitFor(() => expect(puts()).toEqual([{ reasoning_effort: "none" }]))
  })

  it("422: eski seçim geri gelir, neden düğmenin altında; yeni denemede kalkar", async () => {
    setup({ saved: "low", replies: [UNSUPPORTED, { reasoning_effort: "high" }] })
    await userEvent.click(await button("Düşük"))
    await pick("Çok yüksek")
    expect(await screen.findByRole("alert")).toHaveTextContent("Bu model bu düşünme seviyesini desteklemiyor")
    const back = await button("Düşük")
    expect(back).toHaveAccessibleDescription("Bu model bu düşünme seviyesini desteklemiyor")
    await userEvent.click(back)
    await pick("Yüksek")
    expect(await button("Yüksek")).toBeInTheDocument()
    expect(screen.queryByRole("alert")).toBeNull()
  })

  it("öteki hatalarda da eski seçim ve Türkçe neden", async () => {
    setup({ saved: "low", replies: [apiError(403, "forbidden")] })
    await userEvent.click(await button("Düşük"))
    await pick("Yüksek")
    expect(await screen.findByRole("alert")).toHaveTextContent("Bu işlem için yetkin yok")
    expect(await button("Düşük")).toBeInTheDocument()
  })
})
