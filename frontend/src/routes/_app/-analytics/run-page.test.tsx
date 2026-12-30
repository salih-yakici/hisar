/** Koşu sayfası (KAY Kabul 1): başlık, başlatan ve sonuç; yükleniyor, bulunamadı, hata, dolu. */
import { focusManager, onlineManager } from "@tanstack/react-query"
import { act, screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, describe, expect, it, vi } from "vitest"

import type { RunContent, RunDetail } from "@/features/analytics/types"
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

describe("Koşu sayfası › içerik (kurum kaydı açtıysa)", () => {
  const DETAIL = `${API}/detail`
  const VIEWER = me(["analytics.view", "analytics.run_detail.view"])
  const NEUTRAL = "Adımların adı ve sonucu görünür. Soru ve cevap burada yer almaz."
  const detail = (over: Partial<RunContent> = {}): RunContent => ({
    state: "written",
    steps: [],
    truncated: false,
    created_at: "2026-12-30T10:43:00Z",
    ...over,
  })
  const step = { inputs: null, titles: null, files: null, output: null, message: null }
  const searched = detail({
    steps: [{ ...step, id: "c1", inputs: [{ name: "query", text: "güvenlik duvarı fiyatı", state: "full" }] }],
  })
  const recorded = run({ timeline: [{ k: "tool", id: "c1", tool: "web_search", ok: true, count: 8 }] })
  const asked = (fetch: ReturnType<typeof stubApi>) =>
    fetch.mock.calls.filter(([url]) => String(url).endsWith(DETAIL)).length
  const card = () => screen.findByRole("region", { name: "Ne yaptı" })

  it("izin yoksa içerik istenmez, adımlar eskisi gibi", async () => {
    const fetch = stubApi({ [API]: recorded, [DETAIL]: searched })
    await renderRoute(PAGE, ADMIN)
    expect(await card()).toHaveTextContent(NEUTRAL)
    expect(screen.queryByText("güvenlik duvarı fiyatı")).toBeNull()
    expect(asked(fetch)).toBe(0)
  })

  it("koşu okunamadıysa içerik istenmez", async () => {
    const fetch = stubApi({ [API]: apiError(404, "not_found"), [DETAIL]: searched })
    await renderRoute(PAGE, VIEWER)
    await screen.findByText("Koşu bulunamadı; saklama süresi dolmuş olabilir.")
    expect(asked(fetch)).toBe(0)
  })

  it("yükleniyor: adımların yerinde iskelet; hata: bir istek, adımlar kalır, istenince yeniden dener", async () => {
    let reply: unknown = PENDING
    stubApi({ [API]: recorded, [DETAIL]: () => reply })
    const first = await renderRoute(PAGE, VIEWER)
    expect(await within(await card()).findByRole("status")).toBeInTheDocument()
    expect(screen.queryByRole("list", { name: "Adımlar" })).toBeNull()
    first.unmount()

    reply = apiError(500, "internal")
    const fetch = stubApi({ [API]: recorded, [DETAIL]: () => reply })
    await renderRoute(PAGE, VIEWER)
    const alert = await within(await card()).findByRole("alert")
    expect(screen.getByText("Web'de aradı")).toBeInTheDocument()
    expect(asked(fetch)).toBe(1)
    reply = searched
    await userEvent.click(within(alert).getByRole("button", { name: "Tekrar dene" }))
    expect(await screen.findByText("güvenlik duvarı fiyatı")).toBeInTheDocument()
    expect(asked(fetch)).toBe(2)
  })

  it("bir açılış bir istek: odaklanınca, yeniden bağlanınca ve bayatlayınca istenmez; yeniden açılınca istenir", async () => {
    const fetch = stubApi({ [API]: recorded, [DETAIL]: searched, "/usage/runs": [] })
    const { router, queryClient } = await renderRoute(PAGE, VIEWER)
    await screen.findByText("güvenlik duvarı fiyatı")
    expect(await card()).toHaveTextContent(
      "Komutlar ve sonuçlar maskelenmiş ve kısaltılmıştır. Soru ve cevap burada yer almaz."
    )
    await act(async () => {
      focusManager.setFocused(false)
      focusManager.setFocused(true)
      onlineManager.setOnline(false)
      onlineManager.setOnline(true)
      await queryClient.invalidateQueries({ queryKey: ["usage"] })
    })
    focusManager.setFocused(undefined)
    expect(asked(fetch)).toBe(1)
    await act(() => router.navigate({ to: "/analytics/runs" }))
    await waitFor(() => expect(screen.queryByText("güvenlik duvarı fiyatı")).toBeNull())
    await act(() => router.navigate({ to: "/analytics/runs/$runId", params: { runId: ID } }))
    await screen.findByText("güvenlik duvarı fiyatı")
    expect(asked(fetch)).toBe(2)
  })

  it("kayıt kapalıyken Ayarlar'a yönlendirir; ayarı değiştirebilene bağlantı", async () => {
    stubApi({ [API]: recorded, [DETAIL]: detail({ state: "off" }) })
    const view = await renderRoute(PAGE, VIEWER)
    const text = "Komut ve sonuçları da saklamak için: Ayarlar › Koşu ayrıntısı kaydı."
    await waitFor(async () => expect(await card()).toHaveTextContent(text))
    expect(screen.queryByRole("link", { name: /Koşu ayrıntısı kaydı/ })).toBeNull()
    view.unmount()
    await renderRoute(PAGE, me([...VIEWER.permissions, "analytics.run_detail.settings"]))
    expect(await screen.findByRole("link", { name: "Ayarlar › Koşu ayrıntısı kaydı" })).toHaveAttribute(
      "href",
      "/settings?section=org#run-detail"
    )
    expect(await card()).toHaveTextContent(text)
  })

  it.each([
    ["failed", "Bu koşunun komut kaydı yazılamadı."],
    ["expired", "Saklama süresi doldu."],
    ["out_of_scope", "Bu kanalda komut kaydı tutulmaz."],
    ["pending", "Komut kaydı yazılıyor."],
    ["written", "Bu koşuda gösterilecek ayrıntı yok."],
  ] as const)("%s: adımlar kalır, neden içerik olmadığı yazar", async (state, why) => {
    const fetch = stubApi({ [API]: recorded, [DETAIL]: detail({ state }) })
    await renderRoute(PAGE, VIEWER)
    expect(await screen.findByText("Web'de aradı")).toBeInTheDocument()
    expect(await card()).toHaveTextContent(`${NEUTRAL} ${why}`)
    expect(asked(fetch)).toBe(1)
  })
})
