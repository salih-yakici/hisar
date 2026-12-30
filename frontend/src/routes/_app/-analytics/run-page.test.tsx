/** Koşu sayfası (KAY Kabul 1): başlık, başlatan ve sonuç; yükleniyor, bulunamadı, hata, dolu. */
import { screen, within } from "@testing-library/react"
import { afterEach, describe, expect, it, vi } from "vitest"

import type { RunDetail } from "@/features/analytics/types"
import { PENDING, apiError, content, me, renderRoute, stubApi } from "@/test/app-router"

const ID = "7b0e6c1a-2f4d-4a8e-9c3b-5d6e7f809a1b"
const PAGE = `/analytics/runs/${ID}`
const API = `/usage/runs/${ID}`
const ADMIN = me(["analytics.view"])
const run = (over: Partial<RunDetail> = {}): RunDetail => ({
  id: ID,
  api_run_id: null,
  assistant_name: "Teklif asistanı",
  assistant_slug: "teklif",
  channel: "portal",
  completion_tokens: 2310,
  context_tokens: 0,
  duration_ms: 41000,
  error_category: null,
  error_code: null,
  fallback_used: false,
  finish: "answered",
  guard_rule: null,
  history_dropped: 0,
  model_role: "strong",
  outcome: "answered",
  prompt_tokens: 18420,
  request_id: null,
  retries: 0,
  started_at: "2026-12-30T10:42:00Z",
  started_by: { id: "u1", email: "deniz@kurgu.test" },
  timeline: [{ k: "tool", tool: "web_search", ok: true, count: 8 }],
  tool_calls: [],
  turns: 1,
  ...over,
})
const title = (name: string) => screen.findByRole("heading", { level: 1, name })

afterEach(() => vi.unstubAllGlobals())

describe("Koşu sayfası", () => {
  it("yükleniyor: iskelet", async () => {
    stubApi({ [API]: PENDING })
    await renderRoute(PAGE, ADMIN)
    await title("Koşu")
    expect((await content()).getAllByRole("status").length).toBeGreaterThan(0)
  })

  it("dolu: asistan, kanal, başlatan, sonuç ve adımlar", async () => {
    stubApi({ [API]: run() })
    await renderRoute(PAGE, ADMIN)
    await title("Teklif asistanı")
    const page = await content()
    expect(page.getByText(/Portal sohbeti · Koşuyu başlatan: deniz@kurgu\.test$/)).toBeInTheDocument()
    expect(page.getByText("Cevaplandı")).toBeInTheDocument()
    expect(within(page.getByRole("list", { name: "Adımlar" })).getByText("Web'de aradı")).toBeInTheDocument()
  })

  it.each(["portal", "preview", "eval", "task"] as const)("%s: başlatan bilinmiyorsa söyler", async (channel) => {
    stubApi({ [API]: run({ channel, started_by: null }) })
    await renderRoute(PAGE, ADMIN)
    expect(await screen.findByText(/Koşuyu başlatan: Kişi bilgisi yok$/)).toBeInTheDocument()
  })

  it.each(["api", "embed", "voice"] as const)("%s: başlatan satırı hiç çıkmaz", async (channel) => {
    stubApi({ [API]: run({ channel, started_by: null }) })
    await renderRoute(PAGE, ADMIN)
    await title("Teklif asistanı")
    expect(screen.queryByText(/Koşuyu başlatan/)).not.toBeInTheDocument()
  })

  it("bulunamadı: saklama süresi dolmuş olabilir", async () => {
    stubApi({ [API]: apiError(404, "not_found") })
    await renderRoute(PAGE, ADMIN)
    expect(await screen.findByText("Koşu bulunamadı; saklama süresi dolmuş olabilir.")).toBeInTheDocument()
  })

  it("hata: tekrar dene", async () => {
    stubApi({ [API]: apiError(403, "forbidden") })
    await renderRoute(PAGE, ADMIN)
    expect(within(await screen.findByRole("alert")).getByRole("button", { name: "Tekrar dene" })).toBeInTheDocument()
  })
})
