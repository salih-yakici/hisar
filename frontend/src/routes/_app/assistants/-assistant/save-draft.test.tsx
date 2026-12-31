/** Asistan düzenleme › taslağı kaydetme (TPD): kayıttan sonra form temizlenir ve Yayınla açılır. */
import { act, fireEvent, screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, describe, expect, it, vi } from "vitest"

import type { Assistant } from "@/features/assistants/types"
import type { AvailableModel } from "@/lib/models/api"
import type { McpConnection } from "@/lib/mcp-connections/types"
import { apiError, me, renderRoute, stubApi } from "@/test/app-router"

import "./assistant-page" // sayfa parçası ilk testin süresinde değil, dosya yüklenirken dönüşür

const ONE = "/assistants/a1"
const ASSISTANT: Assistant = {
  access: "edit",
  allowed_groups: [],
  code_exec: true,
  collection_ids: [],
  created_at: "2026-12-01T10:00:00Z",
  definition: {
    api_write: "off",
    assistant_memory: false,
    browser: false,
    browser_read_only: false,
    code_exec: true,
    code_network: false,
    max_tool_calls: 30,
    mcp_write: false,
    model: "strong",
    output_format: "markdown",
    plan_approval: false,
    plan_mode: "off",
    retrieval_mode: "auto",
    stream: true,
    subtasks: false,
    system_prompt: "Eski talimat.",
    task_memory: false,
    temperature: 0.2,
    tools: [],
    user_memory: false,
  },
  description: null,
  example_questions: [],
  has_unpublished_changes: false,
  id: "a1",
  model_name: "assistant:teklif",
  name: "Teklif asistanı",
  published_version: 3,
  slug: "teklif",
  template_name: null,
  template_slug: null,
  updated_at: "2026-12-01T10:00:00Z",
  verified: false,
  voice: false,
}
// Örnekleme ayarı olan model: boş kutular çizilmezse hata görünmez
const MODELS: AvailableModel[] = [
  {
    role: "strong",
    name: "hisar-strong",
    context: 32000,
    sampling: [
      { name: "top_p", integer: false, low: 0.05, high: 1, default: 0.95, step: 0.05 },
      { name: "top_k", integer: true, low: 1, high: 100, default: 20 },
    ],
  },
]

const ERP: McpConnection = {
  catalog_slug: null,
  created_at: "2026-12-01T10:00:00Z",
  enabled_tools: ["siparis_ac"],
  hosting: "on-prem",
  id: "c1",
  identity_mode: "tenant",
  kind: "mcp",
  name: "ERP",
  provision_status: "ready",
  review_note: null,
  reviewed_at: null,
  slug: "erp",
  status: "approved",
  url: "https://erp.ornek.com/mcp",
  write_tools: ["siparis_ac"],
}
const VALIDATION = {
  status: 422,
  body: {
    error: {
      code: "validation_error",
      message: "x",
      request_id: "r",
      details: [{ field: "system_prompt", issue: "max" }],
    },
  },
}

type Setup = {
  /** Kaydın reddi */
  refuse?: { status: number; body: unknown }
  definition?: Partial<Assistant["definition"]>
  over?: Partial<Assistant>
}

/** Kayıt isteği `respond` çağrılana kadar bekler: "kaydediliyor" durumu süreye değil teste bağlı. */
async function open({ refuse, definition, over }: Setup = {}) {
  let current: Assistant = { ...ASSISTANT, ...over, definition: { ...ASSISTANT.definition, ...definition } }
  const saved = vi.fn<(body: { definition: Assistant["definition"] }) => void>()
  const fetch = stubApi({
    [ONE]: () => {
      const init = (fetch.mock.lastCall as unknown as [string, RequestInit?])[1]
      if (init?.method === "PUT") {
        const body = JSON.parse(String(init.body))
        saved(body)
        if (refuse) return refuse
        current = { ...current, ...body, has_unpublished_changes: true }
      }
      return current
    },
    [`${ONE}/publish-check`]: () => ({
      has_changes: current.has_unpublished_changes,
      can_publish: true,
      last_eval: null,
      needs_approval: false,
      rules: [],
      skill_updates: [],
    }),
    [`${ONE}/dependencies`]: [],
    "/assistants": () => [current],
    "/assistants/dependency-issues": [],
    "/catalog/assistants": [],
    "/catalog/skills": [],
    "/mcp/connections": [ERP],
    "/models": MODELS,
  })
  let respond = () => {}
  const answered = new Promise<void>((resolve) => (respond = resolve))
  const reply = fetch.getMockImplementation()
  fetch.mockImplementation(async (...args: [string, RequestInit?]) => {
    if (args[1]?.method !== "PUT" || !reply) return reply?.(args[0]) ?? Promise.reject(new Error("fetch"))
    const response = await reply(args[0])
    await answered
    return response
  })
  const { router } = await renderRoute(`${ONE}?step=behavior`, me(["studio.assistants.manage"]))
  const prompt = await screen.findByRole("textbox", { name: /Talimat/ })
  await screen.findByLabelText(/top_p/)
  return { prompt, saved, router, respond }
}

const write = (field: HTMLElement, value: string) => fireEvent.change(field, { target: { value } })
const pressSave = () => userEvent.click(screen.getByRole("button", { name: "Taslağı kaydet" }))
const saving = () => screen.findByRole("button", { name: "Kaydediliyor…" })
async function openStep(name: string) {
  await userEvent.click(screen.getByRole("button", { name: new RegExp(name) }))
  await screen.findByRole("heading", { name })
}

afterEach(() => vi.unstubAllGlobals())

describe("taslağı kaydetme (TPD)", () => {
  it("Davranış'ta talimat değişip kaydedilince form temizlenir, Yayınla açılır; boş örnekleme gönderilmez", async () => {
    const { prompt, saved, respond } = await open()
    write(prompt, "Yeni talimat.")
    const publish = screen.getByRole("button", { name: "Yayınla" })
    expect(publish).toBeDisabled()
    await pressSave()
    expect(await saving()).toBeDisabled()
    expect(prompt).toBeDisabled()
    respond()
    await waitFor(() => expect(publish).toBeEnabled())
    expect(screen.getByText("Taslak kayıtlı.")).toBeInTheDocument()
    expect(saved).toHaveBeenCalledTimes(1)
    const { definition } = saved.mock.calls[0][0]
    expect(definition.system_prompt).toBe("Yeni talimat.")
    expect(definition).not.toHaveProperty("sampling")
  })

  it("yazıp geri alınca form temiz", async () => {
    const { prompt } = await open()
    write(prompt, "Eski talimat.x")
    expect(screen.getByText("Kaydedilmemiş değişiklik var.")).toBeInTheDocument()
    write(prompt, "Eski talimat.")
    expect(screen.getByText("Taslak kayıtlı.")).toBeInTheDocument()
  })

  it("alana bağlı olmayan sunucu hatası şeritte görünür; form kirli kalır", async () => {
    const { prompt, saved, respond } = await open({ refuse: apiError(409, "conflict") })
    write(prompt, "Yeni")
    await pressSave()
    respond()
    const alert = await screen.findByRole("alert")
    const save = screen.getByRole("button", { name: "Taslağı kaydet" })
    expect(alert.parentElement).toContainElement(save)
    expect(saved).toHaveBeenCalledTimes(1)
    expect(save).toBeEnabled()
    expect(screen.getByRole("button", { name: "Yayınla" })).toBeDisabled()
  })

  it("son adımda da tek kaydet düğmesi var", async () => {
    await open()
    await openStep("Dene ve yayınla")
    expect(screen.getAllByRole("button", { name: "Taslağı kaydet" })).toHaveLength(1)
  })
})

describe("kayıtta sunucu hatası: alan kayıt bitince odaklanır", () => {
  it("açık adımdaki girdi", async () => {
    const { prompt, respond } = await open({ refuse: VALIDATION })
    write(prompt, "Yeni")
    await pressSave()
    await saving()
    expect(prompt).toBeDisabled()
    expect(prompt).not.toHaveFocus()
    respond()
    await waitFor(() => expect(prompt).toHaveFocus())
    expect(prompt).toHaveAttribute("aria-invalid", "true")
  })

  it.each([
    ["alt asistan: bölümün başlığı", "delegate_cycle", () => screen.getByRole("button", { name: /^Alt asistanlar/ })],
    ["araç sayısı: ileti", "tool_limit_reached", () => screen.getByRole("alert")],
  ])("%s", async (_, code, target) => {
    const { respond } = await open({ refuse: apiError(422, code) })
    await openStep("Yetenekler")
    await userEvent.click(screen.getByRole("switch", { name: "Hesapla" }))
    await pressSave()
    await saving()
    respond()
    await waitFor(() => expect(target()).toHaveFocus())
  })

  it("kayıt sürerken adım değişirse hatalı alanın adımına dönülür", async () => {
    const { prompt, respond } = await open({ refuse: VALIDATION })
    write(prompt, "Yeni")
    await pressSave()
    await saving()
    await openStep("Yetenekler")
    respond()
    await waitFor(() => expect(screen.getByRole("textbox", { name: /Talimat/ })).toHaveFocus())
  })
})

it("kayıt sürerken sayfadan çıkılırsa gelen alan hatası adresi değiştirmez", async () => {
  const { prompt, router, respond } = await open({ refuse: VALIDATION })
  write(prompt, "Yeni")
  await pressSave()
  await saving()
  await openStep("Yetenekler") // hata başka adımda: sayfa açık olsa o adıma gidilirdi
  await act(() => router.navigate({ to: "/assistants" }))
  await waitFor(() => expect(prompt).not.toBeInTheDocument())
  const navigated = vi.fn()
  router.subscribe("onBeforeNavigate", navigated)
  respond()
  await act(() => new Promise((resolve) => setTimeout(resolve))) // yanıt işlensin
  expect(navigated).not.toHaveBeenCalled()
  expect(router.state.location.pathname).toBe("/assistants")
})

describe("istemci doğrulaması: istek gitmez, hata odaklanır", () => {
  const many = (n: number) => Array.from({ length: n }, (_, i) => `x${i}`)
  const alert = (text: RegExp) => () => {
    const found = screen.getAllByRole("alert").find((el) => text.test(el.textContent))
    if (!found) throw new Error(`ileti yok: ${text}`)
    return found
  }
  const delegates = () => screen.getByRole("button", { name: /^Alt asistanlar/ })
  const AUTO: Setup["definition"] = {
    mcp: ["erp"],
    mcp_write: true,
    mcp_write_connections: ["erp"],
    api_write: "auto",
    api_auto_tools: [],
  }

  // Forma kayıtlı girdisi olmayan alanlar: odağı kütüphane veremez
  it.each<[string, string, Setup, () => HTMLElement]>([
    ["araç sınırı", "Yetenekler", { definition: { tools: many(7) } }, alert(/En fazla 6 araç/)],
    ["bağlı sistem sınırı", "Yetenekler", { definition: { mcp: many(26) } }, alert(/En fazla 25 bağlı sistem/)],
    ["otomatik araç seçilmemiş", "Yetenekler", { definition: AUTO }, alert(/En az bir araç seç/)],
    [
      "alt asistan sınırı",
      "Yetenekler",
      { definition: { delegates: many(4).map((assistant) => ({ assistant, when: "Sor" })) } },
      delegates,
    ],
    [
      "alt asistana ne zaman sorulacağı boş; bulunmayan skill uyarısı odağı almaz",
      "Yetenekler",
      { definition: { skills: ["silinmis"], delegates: [{ assistant: "ik", when: "" }] } },
      delegates,
    ],
    ["koleksiyon sınırı", "Bilgi tabanı", { over: { collection_ids: many(21) } }, alert(/En fazla 20 koleksiyon/)],
  ])("%s", async (_, step, setup, target) => {
    const { prompt, saved } = await open(setup)
    write(prompt, "Yeni")
    await openStep(step)
    await pressSave()
    await waitFor(() => expect(target()).toHaveFocus())
    expect(saved).not.toHaveBeenCalled()
  })

  it("arama yazma kutusunu gizlese de otomatik araç hatası odaklanır", async () => {
    const { prompt } = await open({
      definition: AUTO,
    })
    write(prompt, "Yeni")
    await openStep("Yetenekler")
    write(screen.getByRole("searchbox", { name: "Araçlarda ara" }), "Hesapla")
    await pressSave()
    await waitFor(() => expect(alert(/En az bir araç seç/)()).toHaveFocus())
  })

  it("hata açık adımdaysa adres değişmez; alan odaklanır", async () => {
    const { prompt, saved, router } = await open()
    write(prompt, "")
    const navigated = vi.fn()
    const stop = router.subscribe("onBeforeNavigate", navigated)
    await pressSave()
    await waitFor(() => expect(prompt).toHaveFocus())
    stop()
    expect(prompt).toHaveAttribute("aria-invalid", "true")
    expect(navigated).not.toHaveBeenCalled()
    expect(saved).not.toHaveBeenCalled()
  })

  it("hata başka adımdaysa kaydet o adıma götürür, alan odaklanır", async () => {
    const { prompt, saved } = await open()
    write(prompt, "")
    await openStep("Yetenekler")
    const toTop = vi.mocked(window.scrollTo)
    toTop.mockClear()
    await pressSave()
    await waitFor(() => expect(screen.getByRole("textbox", { name: /Talimat/ })).toHaveFocus())
    expect(toTop).not.toHaveBeenCalled() // sayfa başa sararsa hatalı alan ekran dışında kalır
    expect(saved).not.toHaveBeenCalled()
  })

  it("İleri de hatalı alanı odaklar", async () => {
    const { prompt } = await open()
    write(prompt, "")
    await userEvent.click(screen.getByRole("button", { name: "İleri" }))
    await waitFor(() => expect(prompt).toHaveFocus())
  })
})
