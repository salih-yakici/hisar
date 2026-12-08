import { screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, describe, expect, it, vi } from "vitest"

import { PENDING, apiError, content, me, renderRoute, stubApi } from "@/test/app-router"

const VIEWER = me(["platform.catalog.view"])
const PAGE = "/models"

const PLAYGROUND = [
  { role: "strong", name: "hisar-qwen4", kind: "chat", context: 65536 },
  { role: "embedding", name: "hisar-bge-m3", kind: "embedding", context: 8192, dimensions: 1024 },
  { role: "tts", name: "hisar-voxcpm2", kind: "speech" },
  { role: "reranker", name: "hisar-reranker", kind: "rerank", context: 8192 },
]
const AVAILABLE = [
  {
    role: "strong",
    name: "hisar-qwen4",
    context: 65536,
    sampling: [
      { name: "top_p", low: 0.05, high: 1, default: 0.95, integer: false },
      { name: "top_k", low: 1, high: 100, default: 20, integer: true },
    ],
  },
]
const TENANT = {
  id: "t1",
  name: "Örnek A.Ş.",
  slug: "ornek",
  limits: { request_input_tokens: 100000, request_output_tokens: 8000, team_rpm: 600, team_tpm: 200000 },
}
const full = { "/playground/models": PLAYGROUND, "/models": AVAILABLE, "/tenants/me": TENANT }

afterEach(() => vi.unstubAllGlobals())

describe("Modeller sayfası (MH)", () => {
  it("yükleniyor: başlık ve iskelet", async () => {
    stubApi({ "/playground/models": PENDING, "/models": PENDING, "/tenants/me": PENDING })
    await renderRoute(PAGE, VIEWER)
    expect(await screen.findByRole("heading", { level: 1, name: "Modeller" })).toBeInTheDocument()
    expect((await content()).getAllByRole("status").length).toBeGreaterThan(0)
  })

  it("hata: Türkçe mesaj; Tekrar dene üç sorguyu da yeniden ister", async () => {
    const fetch = stubApi({ ...full, "/models": apiError(500, "internal") })
    await renderRoute(PAGE, VIEWER)
    const alert = await screen.findByRole("alert")
    const calls = (path: string) => fetch.mock.calls.filter(([u]) => new URL(u, "http://x").pathname === `/api${path}`)
    const before = ["/playground/models", "/models", "/tenants/me"].map((p) => calls(p).length)
    await userEvent.click(within(alert).getByRole("button", { name: "Tekrar dene" }))
    await waitFor(() =>
      expect(["/playground/models", "/models", "/tenants/me"].map((p) => calls(p).length)).toEqual(
        before.map((n) => n + 1)
      )
    )
  })

  it("yalnızca kurum ayarları hatada: hata durumu, sınırlar varsayılanla çizilmez", async () => {
    stubApi({ ...full, "/tenants/me": apiError(500, "internal") })
    await renderRoute(PAGE, VIEWER)
    expect(await screen.findByRole("alert")).toBeInTheDocument()
    expect(screen.queryByRole("button", { name: /Sohbet/ })).toBeNull()
  })

  it("boş: kurumda açık model yoksa yönlendiren cümle", async () => {
    stubApi({ ...full, "/playground/models": [], "/models": [] })
    await renderRoute(PAGE, VIEWER)
    expect(await screen.findByText("Kurumunda açık model yok; operatör açınca burada görünür.")).toBeInTheDocument()
  })

  it("dolu: kartlarda gerçek ad; ses tanıma rolü yoksa kartı yok", async () => {
    stubApi(full)
    await renderRoute(PAGE, VIEWER)
    const grid = await screen.findByRole("list", { name: "Modeller" })
    // Kart bir düğme: başlık, rozet, ad ve kullanım erişilebilir adında (içinde başlık öğesi yok)
    const cards = within(grid).getAllByRole("button")
    // Yalnızca modeller (AKB): asistan ve bilgi tabanı kartı yok
    for (const [i, title] of ["Sohbet", "Vektör gömme", "Seslendirme"].entries())
      expect(cards[i]).toHaveAccessibleName(new RegExp(`^${title}`))
    expect(cards).toHaveLength(3)
    expect(within(grid).queryByRole("heading")).toBeNull()
    expect(within(grid).getByText("hisar-voxcpm2")).toBeInTheDocument()
    expect(within(grid).getByText("Bağlam: 65.536 token")).toBeInTheDocument()
  })

  it("?model=speech paneli Seslendirme başlığıyla açar; kapanınca adresten model düşer", async () => {
    stubApi(full)
    const { router } = await renderRoute(`${PAGE}?model=speech`, VIEWER)
    const panel = await screen.findByRole("dialog")
    expect(within(panel).getByRole("heading", { name: "Seslendirme" })).toBeInTheDocument()
    expect(within(panel).getByText(/"model": "hisar-voxcpm2"/)).toBeInTheDocument()
    await userEvent.click(within(panel).getByRole("button", { name: "Kapat" }))
    await waitFor(() => expect(router.state.location.search).toEqual({}))
  })

  it("kurumda açık olmayan ?model= adresten düşer", async () => {
    stubApi(full)
    const { router } = await renderRoute(`${PAGE}?model=transcription`, VIEWER)
    await screen.findByRole("list", { name: "Modeller" })
    await waitFor(() => expect(router.state.location.search).toEqual({}))
    expect(screen.queryByRole("dialog")).toBeNull()
  })

  it("Geri önce paneli kapatır; kapatınca Geri paneli yeniden açmaz (S1)", async () => {
    stubApi(full)
    const { router } = await renderRoute(PAGE, VIEWER)
    await userEvent.click(await screen.findByRole("button", { name: /^Seslendirme/ }))
    expect(await screen.findByRole("dialog")).toBeInTheDocument()
    expect(router.state.location.search).toEqual({ model: "speech" })
    router.history.back()
    await waitFor(() => expect(router.state.location.search).toEqual({}))
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull())
    router.history.forward()
    expect(await screen.findByRole("dialog")).toBeInTheDocument()
    await userEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Kapat" }))
    await waitFor(() => expect(router.state.location.search).toEqual({}))
    // Kapatma yerinde: Geri adres geçmişinde paneli yeniden açmaz
    router.history.back()
    await waitFor(() => expect(router.state.location.search).toEqual({}))
    expect(screen.queryByRole("dialog")).toBeNull()
  })

  it("?model=knowledge paneli açmaz, adresten düşer (AKB: kart kalktı)", async () => {
    stubApi(full)
    const { router } = await renderRoute(`${PAGE}?model=knowledge`, VIEWER)
    await screen.findByRole("list", { name: "Modeller" })
    await waitFor(() => expect(router.state.location.search).not.toHaveProperty("model"))
    expect(screen.queryByRole("dialog")).toBeNull()
  })

  it("?model=embedding panelinde sıralama modeli adı (K1)", async () => {
    stubApi(full)
    await renderRoute(`${PAGE}?model=embedding`, VIEWER)
    const panel = await screen.findByRole("dialog")
    expect(within(panel).getByRole("heading", { name: "Sıralama" })).toBeInTheDocument()
    expect(within(panel).getByText(/Arama sonuçları şu modelle sıralanır:/)).toHaveTextContent(
      "Arama sonuçları şu modelle sıralanır: hisar-reranker"
    )
  })

  it("?model=xyz paneli açmaz", async () => {
    stubApi(full)
    await renderRoute(`${PAGE}?model=xyz`, VIEWER)
    await screen.findByRole("list", { name: "Modeller" })
    expect(screen.queryByRole("dialog")).toBeNull()
  })

  it("karta tıklayınca panel açılır ve adres güncellenir", async () => {
    stubApi(full)
    const { router } = await renderRoute(PAGE, VIEWER)
    await userEvent.click(await screen.findByRole("button", { name: /Vektör gömme/ }))
    expect(await screen.findByRole("dialog")).toBeInTheDocument()
    expect(router.state.location.search).toEqual({ model: "embedding" })
  })

  it("sohbet paneli: sınırlar, şemadan aralık ve öneri; gelişmiş anahtarı örneği değiştirir", async () => {
    stubApi(full)
    await renderRoute(`${PAGE}?model=chat`, VIEWER)
    const panel = await screen.findByRole("dialog")
    expect(within(panel).getByText("Girdi")).toBeInTheDocument()
    expect(within(panel).getByText(/^65\.536\stoken$/)).toBeInTheDocument()
    expect(within(panel).getByText("0,05 – 1")).toBeInTheDocument()
    expect(within(panel).getByText("0,95")).toBeInTheDocument()
    const code = () => panel.querySelector('pre[aria-label="Terminal"]')?.textContent ?? ""
    expect(code()).not.toContain("top_k")
    await userEvent.click(within(panel).getByRole("switch", { name: "Gelişmiş parametrelerle" }))
    expect(code()).toContain('"top_k": 20')
  })

  it("API anahtarları bağlantısı yalnızca anahtarları görebilene", async () => {
    stubApi(full)
    await renderRoute(`${PAGE}?model=chat`, me(["platform.catalog.view", "platform.api_keys.view"]))
    expect(within(await screen.findByRole("dialog")).getByRole("link", { name: "API anahtarları" })).toHaveAttribute(
      "href",
      "/api-keys"
    )
  })
})

describe("menü", () => {
  it("Modeller yalnızca platform.catalog.view ile görünür", async () => {
    stubApi(full)
    await renderRoute("/settings", me(["platform.catalog.view"]))
    expect(await screen.findByRole("link", { name: "Modeller" })).toHaveAttribute("href", "/models")
    vi.unstubAllGlobals()
    stubApi(full)
    document.body.innerHTML = ""
    await renderRoute("/settings", me([]))
    await screen.findByRole("heading", { level: 1, name: "Ayarlar" })
    expect(screen.queryByRole("link", { name: "Modeller" })).toBeNull()
  })
})
