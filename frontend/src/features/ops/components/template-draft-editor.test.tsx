import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { render, screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, describe, expect, it, vi } from "vitest"

import type { OpsTemplateDetail } from "../types"
import { TemplateDraftEditor } from "./template-draft-editor"

vi.mock("sonner", () => ({ toast: { success: vi.fn(), error: vi.fn() } }))

const json = (status: number, body: unknown) =>
  new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } })

/** POST /ops/templates/draft → verilen yanıt; gönderilen gövdeler döner. */
function withDraft(response: () => Response) {
  const fetch = vi.fn(() => Promise.resolve(response()))
  vi.stubGlobal("fetch", fetch)
  return () => fetch.mock.calls.map((c) => JSON.parse(((c as unknown[])[1] as RequestInit).body as string))
}

afterEach(() => vi.unstubAllGlobals())

const DETAIL = {
  slug: "satin-alma",
  status: "published",
  audience: "all",
  audience_tenants: [],
  latest_version: 1,
  created_by: "ops:a@hisar.test",
  updated_at: "2026-10-28T10:00:00Z",
  draft: {
    slug: "satin-alma",
    name: "Satın alma",
    description: "Teklifler",
    model: "strong",
    tools: ["calculate"],
    system_prompt: "Kısa",
  },
  draft_yaml: "slug: satin-alma\nname: Satın alma\n",
  card: null,
  unpublished_changes: false,
  versions: [],
  events: [],
} as unknown as OpsTemplateDetail

function renderEditor(template?: OpsTemplateDetail, onSaved = vi.fn()) {
  const client = new QueryClient({ defaultOptions: { mutations: { retry: false }, queries: { retry: false } } })
  render(
    <QueryClientProvider client={client}>
      <TemplateDraftEditor template={template} onSaved={onSaved} />
    </QueryClientProvider>
  )
  return onSaved
}

describe("TemplateDraftEditor (SK)", () => {
  it("yeni şablonda YAML dosyası yüklenir ve olduğu gibi gönderilir", async () => {
    const sent = withDraft(() => json(200, DETAIL))
    const onSaved = renderEditor()
    const yaml = "slug: satin-alma\nname: Satın alma\n"
    await userEvent.upload(screen.getByLabelText("YAML dosyası"), new File([yaml], "satin-alma.yaml"))
    await waitFor(() => expect(screen.getByLabelText("İçerik")).toHaveValue(yaml))
    await userEvent.click(screen.getByRole("button", { name: "Taslağı kaydet" }))
    await waitFor(() => expect(onSaved).toHaveBeenCalledWith(DETAIL))
    expect(sent()).toEqual([{ yaml }])
  })

  it("form taslağın model ve araçlarını korur; kısa ad kilitli; hata Türkçe", async () => {
    const sent = withDraft(() => json(409, { error: { code: "template_unchanged", message: "x" } }))
    renderEditor(DETAIL)
    expect(screen.getByLabelText("Kısa ad")).toHaveAttribute("readonly")
    const name = screen.getByLabelText("Ad")
    await userEvent.clear(name)
    await userEvent.type(name, "Satın alma asistanı")
    await userEvent.click(screen.getByRole("button", { name: "Taslağı kaydet" }))
    await waitFor(() => expect(screen.getByRole("alert")).toHaveTextContent("yayındaki sürümle aynı"))
    expect(sent()[0].document).toMatchObject({
      name: "Satın alma asistanı",
      model: "strong",
      tools: ["calculate"],
      category: "Genel",
    })
  })
})
