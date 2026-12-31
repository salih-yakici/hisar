/** Asistan düzenleme › taslağı kaydetme (TPD): kayıttan sonra form temizlenir ve Yayınla açılır. */
import { screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, describe, expect, it, vi } from "vitest"

import type { Assistant } from "@/features/assistants/types"
import type { AvailableModel } from "@/lib/models/api"
import { apiError, me, renderRoute, stubApi } from "@/test/app-router"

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

async function open(refuse?: ReturnType<typeof apiError>) {
  let current = ASSISTANT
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
    "/mcp/connections": [],
    "/models": MODELS,
  })
  await renderRoute(`${ONE}?step=behavior`, me(["studio.assistants.manage"]))
  const prompt = await screen.findByRole("textbox", { name: /Talimat/ })
  await screen.findByLabelText(/top_p/)
  return { prompt, saved }
}

afterEach(() => vi.unstubAllGlobals())

describe("taslağı kaydetme (TPD)", () => {
  it("Davranış'ta talimat değişip kaydedilince form temizlenir, Yayınla açılır; boş örnekleme gönderilmez", async () => {
    const { prompt, saved } = await open()
    const user = userEvent.setup()
    await user.clear(prompt)
    await user.type(prompt, "Yeni talimat.")
    expect(screen.getByRole("button", { name: "Yayınla" })).toBeDisabled()
    await user.click(screen.getByRole("button", { name: "Taslağı kaydet" }))
    await waitFor(() => expect(screen.getByRole("button", { name: "Yayınla" })).toBeEnabled())
    expect(screen.getByText("Taslak kayıtlı.")).toBeInTheDocument()
    expect(saved).toHaveBeenCalledTimes(1)
    const { definition } = saved.mock.calls[0][0]
    expect(definition.system_prompt).toBe("Yeni talimat.")
    expect(definition).not.toHaveProperty("sampling")
  })

  it("yazıp geri alınca form temiz", async () => {
    const { prompt } = await open()
    const user = userEvent.setup()
    await user.type(prompt, "x")
    expect(screen.getByText("Kaydedilmemiş değişiklik var.")).toBeInTheDocument()
    await user.type(prompt, "{Backspace}")
    expect(screen.getByText("Taslak kayıtlı.")).toBeInTheDocument()
  })

  it("alana bağlı olmayan sunucu hatası şeritte görünür; form kirli kalır", async () => {
    const { prompt, saved } = await open(apiError(409, "conflict"))
    const user = userEvent.setup()
    await user.type(prompt, "x")
    const save = screen.getByRole("button", { name: "Taslağı kaydet" })
    await user.click(save)
    const alert = await screen.findByRole("alert")
    expect(alert.parentElement).toContainElement(save)
    expect(saved).toHaveBeenCalledTimes(1)
    expect(save).toBeEnabled()
    expect(screen.getByRole("button", { name: "Yayınla" })).toBeDisabled()
  })

  it("hatalı alan başka adımdaysa kaydet o adıma götürür", async () => {
    const { prompt, saved } = await open()
    const user = userEvent.setup()
    await user.clear(prompt)
    await user.click(screen.getByRole("button", { name: /Yetenekler/ }))
    await screen.findByRole("heading", { name: "Yetenekler" })
    await user.click(screen.getByRole("button", { name: "Taslağı kaydet" }))
    expect(await screen.findByRole("textbox", { name: /Talimat/ })).toHaveAttribute("aria-invalid", "true")
    expect(saved).not.toHaveBeenCalled()
  })

  it("son adımda da tek kaydet düğmesi var", async () => {
    await open()
    await userEvent.click(screen.getByRole("button", { name: /Dene ve yayınla/ }))
    await screen.findByRole("heading", { name: "Dene ve yayınla" })
    expect(screen.getAllByRole("button", { name: "Taslağı kaydet" })).toHaveLength(1)
  })
})
