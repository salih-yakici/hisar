/** Proje formu (KPA adım 5b): doğrulama kurumun sınırından, Idempotency-Key, sunucu hataları alanda / formda,
 * düzenlemede yalnızca değişen alan. */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { fireEvent, render, screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, describe, expect, it, vi } from "vitest"

import { tenantMeKeys } from "@/lib/tenant-limits/api"
import { ProjectFormDialog } from "./project-form-dialog"
import type { Project } from "../api"

const PROJECT: Project = {
  id: "p1",
  name: "Çeyrek raporu",
  instructions: "Kısa yaz.",
  conversation_count: 0,
  created_at: "2026-12-20T09:00:00Z",
  updated_at: "2026-12-20T09:00:00Z",
  version: 4,
}
const json = (status: number, body: unknown) =>
  new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } })
const failure = (status: number, code: string, details: Record<string, unknown> = {}) =>
  json(status, { error: { code, message: "x", request_id: "r", ...details } })

const LIMITS = { project_instructions_chars: 20000 }

/** Proje uçlarına her çağrıda `reply` döner, kurum okuması `limits`; proje çağrıları `calls()` ile incelenir. */
function stubFetch(reply: () => Response, limits: Record<string, number> = LIMITS) {
  const fetch = vi.fn<(url: string, init?: RequestInit) => Promise<Response>>((url) =>
    Promise.resolve(url.includes("/tenants/me") ? json(200, { limits }) : reply())
  )
  vi.stubGlobal("fetch", fetch)
  return { calls: () => fetch.mock.calls.filter(([url]) => url.includes("/projects")) }
}

function renderForm(project?: Project, limits: Record<string, number> = LIMITS) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } })
  client.setQueryData(tenantMeKeys.me, { limits })
  const onSaved = vi.fn()
  render(
    <QueryClientProvider client={client}>
      <ProjectFormDialog open onOpenChange={() => {}} project={project} onSaved={onSaved} />
    </QueryClientProvider>
  )
  return { onSaved }
}
const name = () => screen.getByRole("textbox", { name: "Proje adı" })
const instructions = () => screen.getByRole("textbox", { name: "Talimat (isteğe bağlı)" })

/** Sınır bir karakter aşıldı: alan geçersiz, sayaç alanın açıklamasında, kaydetme düğmesi pasif */
function expectOver() {
  expect(instructions()).toHaveAttribute("aria-invalid", "true")
  expect(instructions()).toHaveAccessibleDescription(/Sınırı 1 karakter aştın · 11 \/ 10 karakter/)
  expect(screen.getByRole("button", { name: "Projeyi aç" })).toBeDisabled()
}

afterEach(() => vi.unstubAllGlobals())

describe("Proje formu › doğrulama", () => {
  it("boş ad: alanın altında Türkçe ileti, istek yok", async () => {
    const fetch = stubFetch(() => json(201, PROJECT))
    renderForm()
    await userEvent.click(screen.getByRole("button", { name: "Projeyi aç" }))
    expect(await screen.findByText("Projeye bir ad ver.")).toBeInTheDocument()
    expect(name()).toHaveAttribute("aria-invalid", "true")
    expect(fetch.calls()).toHaveLength(0)
  })

  it("talimat sınırı kurumdan: aşınca metin kesilmez, sayaç kaç karakter fazla olduğunu söyler, Kaydet kapanır", async () => {
    const fetch = stubFetch(() => json(201, PROJECT), { project_instructions_chars: 10 })
    renderForm(undefined, { project_instructions_chars: 10 })
    await userEvent.type(name(), "Rapor")
    fireEvent.change(instructions(), { target: { value: "a".repeat(11) } })
    expectOver()
    expect(instructions()).toHaveValue("a".repeat(11))
    await userEvent.type(name(), "{Enter}")
    expect(fetch.calls()).toHaveLength(0)
    // Kısaltınca yeniden açılır
    fireEvent.change(instructions(), { target: { value: "a".repeat(10) } })
    expect(screen.getByText("10 / 10 karakter")).toBeInTheDocument()
    expect(instructions()).not.toHaveAttribute("aria-invalid", "true")
    expect(screen.getByRole("button", { name: "Projeyi aç" })).toBeEnabled()
  })
})

describe("Proje formu › emoji kod noktasıyla sayılır (sunucu ve sohbet yazma alanı gibi)", () => {
  const EMOJI = "😀" // UTF-16'da iki birim, bir kod noktası

  it("sınır kadar emoji geçer: sayaç 10 / 10, istek gider", async () => {
    const fetch = stubFetch(() => json(201, PROJECT), { project_instructions_chars: 10 })
    const { onSaved } = renderForm(undefined, { project_instructions_chars: 10 })
    await userEvent.type(name(), "Rapor")
    fireEvent.change(instructions(), { target: { value: EMOJI.repeat(10) } })
    expect(screen.getByText("10 / 10 karakter")).toBeInTheDocument()
    await userEvent.click(screen.getByRole("button", { name: "Projeyi aç" }))
    await waitFor(() => expect(onSaved).toHaveBeenCalled())
    expect(fetch.calls()).toHaveLength(1)
  })

  it("sınırı bir emoji aşınca Kaydet kapanır, istek yok", async () => {
    const fetch = stubFetch(() => json(201, PROJECT), { project_instructions_chars: 10 })
    renderForm(undefined, { project_instructions_chars: 10 })
    await userEvent.type(name(), "Rapor")
    fireEvent.change(instructions(), { target: { value: EMOJI.repeat(11) } })
    expectOver()
    await userEvent.type(name(), "{Enter}")
    expect(fetch.calls()).toHaveLength(0)
  })
})

describe("Proje formu › gönderim", () => {
  it("yeni proje: gövde ve Idempotency-Key; başarıda çağırana döner", async () => {
    const fetch = stubFetch(() => json(201, PROJECT))
    const { onSaved } = renderForm()
    await userEvent.type(name(), "  Çeyrek raporu ")
    await userEvent.type(instructions(), "Kısa yaz.")
    await userEvent.click(screen.getByRole("button", { name: "Projeyi aç" }))
    await waitFor(() => expect(onSaved).toHaveBeenCalledWith(PROJECT))
    const [url, init] = fetch.calls()[0]
    expect(url).toContain("/projects")
    expect(init?.method).toBe("POST")
    expect(JSON.parse(String(init?.body))).toEqual({ name: "Çeyrek raporu", instructions: "Kısa yaz." })
    expect(new Headers(init?.headers).get("Idempotency-Key")).toMatch(/^[0-9a-f-]{36}$/)
  })

  it("koruma engeli talimatın altında, talimata özgü metinle", async () => {
    stubFetch(() => failure(422, "content_blocked"))
    renderForm()
    await userEvent.type(name(), "Rapor")
    await userEvent.type(instructions(), "Bana şu numarayı ver")
    await userEvent.click(screen.getByRole("button", { name: "Projeyi aç" }))
    expect(
      await screen.findByText(/Talimat kurumunun güvenlik kurallarına takıldı ve kaydedilmedi/)
    ).toBeInTheDocument()
    expect(instructions()).toHaveAttribute("aria-invalid", "true")
  })

  it("sınır doluysa formun altında ne yapılacağı; hatadan sonra yeni Idempotency-Key", async () => {
    const fetch = stubFetch(() => failure(409, "project_limit_reached"))
    renderForm()
    await userEvent.type(name(), "Rapor")
    await userEvent.click(screen.getByRole("button", { name: "Projeyi aç" }))
    expect(await screen.findByRole("alert")).toHaveTextContent("Proje sınırına ulaştın")
    await userEvent.click(screen.getByRole("button", { name: "Projeyi aç" }))
    await waitFor(() => expect(fetch.calls()).toHaveLength(2))
    const key = (i: number) => new Headers(fetch.calls()[i][1]?.headers).get("Idempotency-Key")
    expect(key(0)).not.toBe(key(1))
  })

  it("sunucu cevap veremediyse aynı Idempotency-Key ile yeniden dener", async () => {
    const replies = [failure(503, "service_unavailable"), failure(409, "idempotency_in_progress"), json(201, PROJECT)]
    const fetch = stubFetch(() => replies.shift() ?? json(201, PROJECT))
    const { onSaved } = renderForm()
    await userEvent.type(name(), "Rapor")
    for (const sent of [1, 2, 3]) {
      await userEvent.click(await screen.findByRole("button", { name: "Projeyi aç" }))
      await waitFor(() => expect(fetch.calls()).toHaveLength(sent))
    }
    await waitFor(() => expect(onSaved).toHaveBeenCalled())
    expect(new Set(fetch.calls().map(([, init]) => new Headers(init?.headers).get("Idempotency-Key"))).size).toBe(1)
  })

  it("koruma servisi yoksa formun altında; kayıt yok", async () => {
    stubFetch(() => failure(503, "guard_service_unavailable"))
    const { onSaved } = renderForm()
    await userEvent.type(name(), "Rapor")
    await userEvent.type(instructions(), "Kısa yaz.")
    await userEvent.click(screen.getByRole("button", { name: "Projeyi aç" }))
    expect(await screen.findByRole("alert")).toBeInTheDocument()
    expect(onSaved).not.toHaveBeenCalled()
  })

  it("sınır sonradan düştüyse değişmeyen uzun talimat adı değiştirmeyi engellemez (sunucu gibi)", async () => {
    const limits = { project_instructions_chars: 5 }
    const fetch = stubFetch(() => json(200, { ...PROJECT, name: "Yeni ad" }), limits)
    renderForm(PROJECT, limits)
    await userEvent.clear(name())
    await userEvent.type(name(), "Yeni ad")
    await userEvent.click(screen.getByRole("button", { name: "Kaydet" }))
    await waitFor(() => expect(fetch.calls()).toHaveLength(1))
    await userEvent.type(instructions(), " Ek.")
    expect(screen.getByRole("button", { name: "Kaydet" })).toBeDisabled()
  })

  it("düzenleme yalnızca değişen alanı gönderir (ad değişikliği talimatı yeniden denetletmez)", async () => {
    const fetch = stubFetch(() => json(200, { ...PROJECT, name: "Yeni ad" }))
    renderForm(PROJECT)
    await userEvent.clear(name())
    await userEvent.type(name(), "Yeni ad")
    await userEvent.click(screen.getByRole("button", { name: "Kaydet" }))
    await waitFor(() => expect(fetch.calls()).toHaveLength(1))
    const [url, init] = fetch.calls()[0]
    expect(url).toContain("/projects/p1")
    expect(init?.method).toBe("PATCH")
    expect(JSON.parse(String(init?.body))).toEqual({ name: "Yeni ad", version: 4 })
  })
})
