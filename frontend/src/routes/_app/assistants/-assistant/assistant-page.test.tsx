import { screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, describe, expect, it, vi } from "vitest"

import type { Assistant } from "@/features/assistants/types"
import { PENDING, apiError, content, me, renderRoute, stubApi } from "@/test/app-router"

const ID = "a1"
const PAGE = `/assistants/${ID}`
const ONE = `/assistants/${ID}`
const USER = me([])

const ASSISTANT: Assistant = {
  access: "view",
  allowed_groups: [],
  code_exec: true,
  collection_ids: [],
  created_at: "2026-11-01T10:00:00Z",
  definition: {
    api_write: "off",
    assistant_memory: false,
    browser: false,
    browser_read_only: true,
    code_exec: false,
    code_network: false,
    max_tool_calls: 8,
    mcp_write: false,
    model: "strong",
    output_format: "markdown",
    plan_approval: false,
    retrieval_mode: "routed",
    stream: true,
    subtasks: false,
    system_prompt: "Kısa cevap ver.",
    task_memory: false,
    temperature: 0.2,
    tools: [],
    user_memory: false,
  },
  description: null,
  example_questions: [],
  has_unpublished_changes: false,
  id: ID,
  model_name: "hisar-strong",
  name: "İK asistanı",
  slug: "ik",
  template_name: null,
  template_slug: null,
  updated_at: "2026-11-01T10:00:00Z",
  verified: false,
  voice: false,
}

afterEach(() => vi.unstubAllGlobals())

describe("Asistan sayfası", () => {
  it("yükleniyor: iskelet", async () => {
    stubApi({ [ONE]: PENDING })
    await renderRoute(PAGE, USER)
    expect((await content()).getByRole("status")).toHaveTextContent("Yükleniyor…")
  })

  it("boş: asistan yoksa (404) listeye döndürür", async () => {
    stubApi({ [ONE]: apiError(404, "not_found") })
    await renderRoute(PAGE, USER)
    expect(await screen.findByText(/Bu asistan bulunamadı/)).toBeInTheDocument()
    expect((await content()).getByRole("link", { name: "Asistanlara dön" })).toHaveAttribute("href", "/assistants")
  })

  it("hata: Türkçe mesaj ve tekrar dene", async () => {
    stubApi({ [ONE]: apiError(403, "forbidden") })
    await renderRoute(PAGE, USER)
    const alert = await screen.findByRole("alert")
    expect(alert).toHaveTextContent("Bu işlem için yetkin yok")
    expect(within(alert).getByRole("button", { name: "Tekrar dene" })).toBeInTheDocument()
  })

  it("dolu: sihirbaz asistanla açılır; görür kademesi düzenleme eylemi görmez", async () => {
    // Sihirbaz şablon kataloğunu bekler (boş katalog yeter)
    stubApi({ [ONE]: ASSISTANT, "/catalog/assistants": [] })
    await renderRoute(PAGE, USER)
    expect(await screen.findByText("İK asistanı")).toBeInTheDocument()
    expect(document.title).toContain("İK asistanı")
    expect(screen.queryByRole("button", { name: /Arşivle/ })).toBeNull()
  })

  it("Yeni araç bağla: panel formun üstünde açılır, kaydedilmemiş seçim kaybolmaz (ARC Kabul 5)", async () => {
    stubApi({ [ONE]: { ...ASSISTANT, access: "edit" }, "/catalog/assistants": [], "/mcp/connections": [] })
    await renderRoute(`${PAGE}?step=capabilities`, me(["studio.assistants.manage", "connections.manage"]))
    const user = userEvent.setup()
    await user.click(await screen.findByRole("switch", { name: "Hesapla" }))
    await user.click(screen.getByRole("button", { name: "Yeni araç bağla" }))
    expect(screen.getByRole("dialog", { name: "Araç ekle" })).toBeInTheDocument()
    await user.keyboard("{Escape}")
    expect(await screen.findByRole("switch", { name: "Hesapla" })).toBeChecked()
  })

  it("bağlantı yönetemeyen düzenleyen “Yeni araç bağla”yı görmez", async () => {
    stubApi({ [ONE]: { ...ASSISTANT, access: "edit" }, "/catalog/assistants": [], "/mcp/connections": [] })
    await renderRoute(`${PAGE}?step=capabilities`, USER)
    expect(await screen.findByRole("switch", { name: "Hesapla" })).toBeInTheDocument()
    expect(screen.queryByRole("button", { name: "Yeni araç bağla" })).toBeNull()
  })

  it("Değerlendir: karşılaştırılan koşular URL'den gelir, değişince URL'ye yazılır (IAK)", async () => {
    const [A, B, C] = ["a", "b", "c"].map((x) => `${x.repeat(8)}-0000-4000-8000-000000000000`)
    const run = (id: string, day: number) => ({
      id,
      status: "done",
      draft: false,
      total: 1,
      done: 1,
      passed: 1,
      partial: 0,
      failed: 0,
      error: null,
      created_at: `2026-12-${day}T09:30:00Z`,
      repeats: 1,
      unstable: 0,
      target: "draft",
      version: null,
    })
    const compare = vi.fn<(url: URL) => unknown>(() => PENDING)
    stubApi({
      [ONE]: { ...ASSISTANT, access: "edit" },
      "/catalog/assistants": [],
      [`${ONE}/eval/cases`]: [],
      [`${ONE}/eval/runs`]: [run(C, 28), run(B, 27), run(A, 26)],
      [`${ONE}/eval/compare`]: compare,
    })
    const { router } = await renderRoute(`${PAGE}?step=evaluate&tab=compare&base=${A}&other=${C}`, USER)
    const base = await screen.findByRole("combobox", { name: /Karşılaştırılan \(eski\)/ })
    expect(base).toHaveValue(A)
    expect(compare.mock.calls[0][0].search).toBe(`?base=${A}&other=${C}`)
    await userEvent.selectOptions(base, B)
    await waitFor(() =>
      expect(router.state.location.search).toEqual({ step: "evaluate", tab: "compare", base: B, other: C })
    )
  })
})
