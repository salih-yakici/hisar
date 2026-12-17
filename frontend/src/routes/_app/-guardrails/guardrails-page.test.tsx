import { fireEvent, screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, describe, expect, it, vi } from "vitest"

import type { GuardCheck } from "@/features/guardrails/types"
import { PENDING, apiError, content, me, renderRoute, stubApi } from "@/test/app-router"
import { floor, profile, status } from "@/features/guardrails/test-fixtures"

const VIEW = "platform.guardrails.view"
const MANAGE = "platform.guardrails.manage"
const OWNER = me([VIEW, MANAGE, "platform.guardrails.floor"])
const ADMIN = me([VIEW, MANAGE])
const MEMBER = me([VIEW])
const PAGE = "/guardrails"

const MONITOR = profile({ id: "p-cs", name: "Müşteri hizmetleri", is_default: false })
MONITOR.policy = { ...MONITOR.policy, mode: "monitor" }

const base = (over: Record<string, unknown> = {}) => ({
  "/guardrails/profiles": [profile(), MONITOR],
  "/guardrails/floor": floor(),
  "/guardrails/status": status(),
  "/guardrails/activity": { days: 7, rows: [] },
  ...over,
})

afterEach(() => vi.unstubAllGlobals())

describe("Koruma sayfası", () => {
  it("yükleniyor: başlık, sekmeler ve iskelet", async () => {
    stubApi({ "/guardrails/profiles": PENDING })
    await renderRoute(PAGE, OWNER)
    expect(await screen.findByRole("heading", { level: 1, name: "Koruma" })).toBeInTheDocument()
    const page = await content()
    expect(page.getByRole("tab", { name: "Profiller" })).toHaveAttribute("aria-selected", "true")
    expect(page.getAllByRole("status").length).toBeGreaterThan(0)
  })

  it("boş: profil yoksa ilk profili oluşturmaya yönlendirir", async () => {
    stubApi(base({ "/guardrails/profiles": [] }))
    await renderRoute(PAGE, OWNER)
    expect(await screen.findByText(/Henüz koruma profili yok/)).toBeInTheDocument()
    expect(screen.getByRole("button", { name: "Yeni profil" })).toBeEnabled()
  })

  it("hata: Türkçe mesaj ve tekrar dene", async () => {
    stubApi(base({ "/guardrails/profiles": apiError(403, "forbidden") }))
    await renderRoute(PAGE, OWNER)
    const alert = await screen.findByRole("alert")
    expect(alert).toHaveTextContent("Bu işlem için yetkin yok")
    expect(within(alert).getByRole("button", { name: "Tekrar dene" })).toBeInTheDocument()
  })

  it("dolu: profiller kip rozeti ve varsayılan işaretiyle", async () => {
    stubApi(base())
    await renderRoute(PAGE, OWNER)
    const table = await screen.findByRole("table", { name: "Koruma profilleri" })
    const rows = within(table).getAllByRole("row")
    const cs = rows.find((r) => r.textContent?.includes("Müşteri hizmetleri"))
    expect(cs).toBeDefined()
    if (cs) expect(within(cs).getByText("İzle")).toBeInTheDocument()
    const def = rows.find((r) => within(r).queryByText("Uygula"))
    expect(def).toBeDefined()
    // Varsayılan profilin adı etiketle aynıysa etiket ikinci kez yazılmaz
    if (def) expect(within(def).getAllByText("Kurum varsayılanı")).toHaveLength(1)
  })

  it("adı değişmiş varsayılan profil rozetle işaretlenir", async () => {
    stubApi(base({ "/guardrails/profiles": [profile({ name: "Genel" }), MONITOR] }))
    await renderRoute(PAGE, OWNER)
    const table = await screen.findByRole("table", { name: "Koruma profilleri" })
    const def = within(table)
      .getAllByRole("row")
      .find((r) => r.textContent?.includes("Genel"))
    expect(def && within(def).getByText("Kurum varsayılanı")).toBeInTheDocument()
  })

  it("durum ucu sağlıksızken uyarı şeridi", async () => {
    stubApi(base({ "/guardrails/status": status({ judge_healthy: false, judge_error_at: "2026-12-09T10:00:00Z" }) }))
    await renderRoute(PAGE, OWNER)
    expect(await screen.findByText("Koruma modeli yanıt vermiyor; istekler anlamsal denetimsiz geçiyor.")).toBeVisible()
    expect(screen.getByText(/Son hata:/)).toBeInTheDocument()
  })

  it("servise ulaşılamıyorsa servis uyarısı", async () => {
    stubApi(base({ "/guardrails/status": status({ reachable: false }) }))
    await renderRoute(PAGE, OWNER)
    expect(await screen.findByText("Koruma servisine ulaşılamıyor; istekler denetimsiz geçiyor.")).toBeVisible()
  })

  it("taban kilidi: tabandaki kategori ve varlık profilde kilitli, altındaki seçenek kapalı", async () => {
    stubApi(
      base({
        "/guardrails/floor": floor({
          output: { threat: "block" },
          entities: { iban: { enabled: true, action: "mask" } },
          scan_output: true,
        }),
      })
    )
    await renderRoute(`${PAGE}?profile=p-cs`, OWNER)
    const threat = await screen.findByRole("combobox", { name: "Tehdit / şiddet, Asistan cevabı" })
    expect(threat).toHaveValue("block")
    expect(within(threat).getByRole("option", { name: "Kapalı" })).toBeDisabled()
    expect(within(threat).getByRole("option", { name: "İşaretle" })).toBeDisabled()
    const iban = screen.getByRole("combobox", { name: "IBAN eylemi" })
    expect(iban).toHaveValue("mask")
    expect(within(iban).getByRole("option", { name: "Kapalı" })).toBeDisabled()
    const scan = screen.getByRole("switch", { name: /Model cevaplarını da tara/ })
    expect(scan).toBeChecked()
    expect(scan).toBeDisabled()
    expect(screen.getAllByText("Tabandan")).toHaveLength(3)
    expect(
      screen.getByText(
        "Araç çağrılarına giden değerler maskelenmez; çıktı taraması açıksa yalnızca engel kuralları uygulanır."
      )
    ).toBeVisible()
  })

  it("Enter konu adında konuyu ekler, profili kaydetmez; kural etiketinde de", async () => {
    const fetch = stubApi(base())
    await renderRoute(`${PAGE}?profile=p-cs`, OWNER)
    const user = userEvent.setup()
    await user.type(await screen.findByRole("textbox", { name: "Tanım" }), "Rakip firmaların ürün fiyatlarını sorma.")
    await user.type(screen.getByRole("textbox", { name: "Konu adı" }), "Rakip fiyatları{Enter}")
    expect(await screen.findByText("Rakip fiyatları")).toBeInTheDocument()
    await user.type(screen.getByRole("textbox", { name: "Kelime ya da ifade" }), "proje-zeytin")
    await user.type(screen.getByRole("textbox", { name: "Etiket" }), "Gizli proje{Enter}")
    expect(await screen.findByText("Gizli proje")).toBeInTheDocument()
    // Kayıt ucu (PUT /guardrails/profiles/p-cs) hiç çağrılmadı
    const writes = fetch.mock.calls.filter(([u]) => u.endsWith("/guardrails/profiles/p-cs"))
    expect(writes).toHaveLength(0)
  })

  it("konu sınırı (409) konular alanının altında", async () => {
    stubApi(base({ "/guardrails/profiles/p-cs": apiError(409, "guard_topic_limit_reached") }))
    await renderRoute(`${PAGE}?profile=p-cs`, OWNER)
    const user = userEvent.setup()
    await user.type(await screen.findByRole("textbox", { name: "Ad" }), " 2")
    await user.click(screen.getByRole("button", { name: "Kaydet" }))
    expect(await screen.findByText(/Yasak konu sınırına ulaştın/)).toBeInTheDocument()
  })

  it("izin: üye profilleri görür, oluşturamaz, Dene sekmesi yok; taban salt okunur", async () => {
    stubApi(base())
    await renderRoute(PAGE, MEMBER)
    await screen.findByRole("table", { name: "Koruma profilleri" })
    expect(screen.queryByRole("button", { name: "Yeni profil" })).toBeNull()
    expect(screen.queryByRole("tab", { name: "Dene" })).toBeNull()
    expect(screen.getAllByRole("button", { name: "Gör" }).length).toBeGreaterThan(0)
  })

  it("izin: profil düzenleyen tabanı değiştiremez, kurum sahibi değiştirir", async () => {
    stubApi(base())
    const view = await renderRoute(`${PAGE}?tab=floor`, ADMIN)
    expect(await screen.findByText("Tabanı kurum sahibi değiştirir; burada salt okunur.")).toBeInTheDocument()
    expect(screen.queryByRole("button", { name: "Tabanı kaydet" })).toBeNull()
    view.unmount()
    vi.unstubAllGlobals()
    stubApi(base())
    await renderRoute(`${PAGE}?tab=floor`, OWNER)
    expect(await screen.findByRole("button", { name: "Tabanı kaydet" })).toBeInTheDocument()
  })

  it("kısıt mesajı: profil sınırı kurumdan, sayı iletiye yer tutucuyla", async () => {
    stubApi(base({ "/tenants/me": { limits: { guard_profiles_per_tenant: 2 }, timezone: "UTC" } }))
    await renderRoute(PAGE, OWNER)
    expect(await screen.findByText("En fazla 2 profil.")).toBeInTheDocument()
    expect(screen.getByRole("button", { name: "Yeni profil" })).toBeDisabled()
  })
})

const check = (over: Partial<GuardCheck>): GuardCheck => ({
  verdict: "allow",
  mode: "enforce",
  text: "Merhaba",
  blocked_by: null,
  unchecked: false,
  refusal: null,
  profile_id: "p-default",
  findings: [],
  ...over,
})

describe("Koruma › Dene", () => {
  async function run(result: GuardCheck) {
    const fetch = stubApi(base({ "/guardrails/check": result }))
    await renderRoute(`${PAGE}?tab=try`, OWNER)
    fireEvent.click(await screen.findByRole("button", { name: "Denetle" }))
    return fetch
  }

  it("profil seçicide varsayılan etiketi bir kez yazılır", async () => {
    stubApi(base())
    await renderRoute(`${PAGE}?tab=try`, OWNER)
    expect(await screen.findByRole("option", { name: "Kurum varsayılanı · Uygula" })).toBeInTheDocument()
  })

  it("güvenli: maskelenmiş metin ve API örneği", async () => {
    const fetch = await run(
      check({
        verdict: "mask",
        text: "TC [TCKN_REDACTED]",
        findings: [{ kind: "entity", label: "TCKN", side: "input", outcome: "masked", count: 1 }],
      })
    )
    expect(await screen.findByText("Güvenli")).toBeInTheDocument()
    expect(screen.getByText("TC kimlik no")).toBeInTheDocument()
    expect(screen.getByText("[TCKN_REDACTED]")).toBeInTheDocument()
    expect(screen.getByRole("button", { name: "Kodu göster" })).toBeInTheDocument()
    const call = fetch.mock.calls.find(([url]) => String(url).endsWith("/guardrails/check"))
    expect(call).toBeDefined()
  })

  it("güvenli değil: engel ve ret cümlesi", async () => {
    await run(
      check({
        verdict: "block",
        refusal: "Yardımcı olamıyorum.",
        findings: [{ kind: "category", label: "threat", side: "input", outcome: "blocked", count: 1 }],
      })
    )
    expect(await screen.findByText("Güvenli değil")).toBeInTheDocument()
    expect(screen.getByText("Tehdit / şiddet")).toBeInTheDocument()
    expect(screen.getByText("Yardımcı olamıyorum.")).toBeInTheDocument()
  })

  it("izle kipi: uygulansaydı engellenirdi", async () => {
    await run(
      check({
        mode: "monitor",
        findings: [{ kind: "category", label: "insult", side: "input", outcome: "would_block", count: 1 }],
      })
    )
    expect(await screen.findByText("Güvenli değil")).toBeInTheDocument()
    expect(screen.getByText(/uygulansaydı engellenirdi/)).toBeInTheDocument()
    await waitFor(() => expect(screen.getByText("Uygulansaydı: engellenirdi")).toBeInTheDocument())
  })
})

describe("Koruma › İnternette arama (WA)", () => {
  const SETTINGS = { allowed: false, editable: true, set_by: null, monthly_limit: 300 }

  it("asistanları görene panel; izinli kişi anahtarı değiştirebilir", async () => {
    stubApi(base({ "/tenants/me/web-search": SETTINGS, "/assistants": [] }))
    await renderRoute(PAGE, me([VIEW, "studio.assistants.view", "harness.tasks.limits"]))
    const panel = await screen.findByRole("region", { name: "İnternette arama" })
    expect(await within(panel).findByRole("switch", { name: "Asistanlar internette arayabilir" })).toBeEnabled()
  })

  it("görev ayarı izni yoksa salt okunur", async () => {
    stubApi(base({ "/tenants/me/web-search": SETTINGS, "/assistants": [] }))
    await renderRoute(PAGE, me([VIEW, "studio.assistants.view"]))
    const panel = await screen.findByRole("region", { name: "İnternette arama" })
    expect(await within(panel).findByRole("switch", { name: "Asistanlar internette arayabilir" })).toBeDisabled()
  })

  it("asistanları göremeyene panel yok", async () => {
    stubApi(base())
    await renderRoute(PAGE, MEMBER)
    await screen.findByRole("heading", { level: 1, name: "Koruma" })
    expect(screen.queryByRole("region", { name: "İnternette arama" })).toBeNull()
  })
})
