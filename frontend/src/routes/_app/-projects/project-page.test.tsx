/** Proje sayfası (KPA, PJY): kendi adresinde dört durum, 404 / 403, kapalı kurum ve silme onayı. */
import { screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, describe, expect, it, vi } from "vitest"

import { apiError, content, PENDING, renderRoute, stubApi } from "@/test/app-router"
import { asksProjects, generalOff, limits, MEMBER, PID, project, routes, TENANT } from "./projects.fixture"

const PAGE = `/projects/${PID}`
const composer = () => screen.getByRole("textbox", { name: "Mesajın" })
/** Sahte fetch çağrısının ikinci argümanı (istek ayarı); `stubApi` tipi yalnızca adresi bildirir. */
const initOf = (call: unknown[]): unknown => call[1]
const methods = (fetch: ReturnType<typeof stubApi>) =>
  fetch.mock.calls.map((call: unknown[]) => {
    const init = initOf(call)
    return init && typeof init === "object" && "method" in init ? init.method : "GET"
  })

afterEach(() => {
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

describe("Proje sayfası › dört durum", () => {
  it("yükleniyor: iskelet, yazma alanı yok", async () => {
    stubApi(routes({ [`/projects/${PID}`]: PENDING }))
    await renderRoute(PAGE, MEMBER)
    const page = await content()
    expect(await page.findByRole("status")).toHaveTextContent("Yükleniyor…")
    expect(screen.queryByRole("textbox", { name: "Mesajın" })).toBeNull()
  })

  it("hata: Türkçe mesaj ve tekrar dene", async () => {
    stubApi(routes({ [`/projects/${PID}`]: apiError(500, "internal_error") }))
    await renderRoute(PAGE, MEMBER)
    const alert = await screen.findByRole("alert")
    expect(within(alert).getByRole("button", { name: "Tekrar dene" })).toBeInTheDocument()
  })

  it("boş: talimatsız ve sohbetsiz proje ne yapılacağını söyler", async () => {
    stubApi(
      routes({
        [`/projects/${PID}`]: project({ instructions: "", conversation_count: 0 }),
        "/conversations": [],
      })
    )
    await renderRoute(PAGE, MEMBER)
    expect(await screen.findByText(/Bu projede henüz sohbetin yok/)).toBeInTheDocument()
    expect(screen.getByText(/Talimat yok\. Bu projedeki her sohbette/)).toBeInTheDocument()
    expect(screen.getByRole("button", { name: "Talimat ekle" })).toBeInTheDocument()
  })

  it("dolu: ad, gizlilik, talimat ve sayaç kurumdan, sohbetler, yazma alanında proje çipi", async () => {
    stubApi(routes({ "/tenants/me": { ...TENANT, limits: limits({ project_instructions_chars: 1500 }) } }))
    await renderRoute(PAGE, MEMBER)
    expect(await screen.findByRole("heading", { name: "Çeyrek satış raporu" })).toBeInTheDocument()
    expect(screen.getByText("Yalnızca sen görürsün")).toBeInTheDocument()
    expect(screen.getByText(/Tabloları bölge sırasıyla ver/)).toBeInTheDocument()
    expect(screen.getByText(/\/ 1\.500 karakter/)).toBeInTheDocument()
    expect(await screen.findByRole("button", { name: /Bölge bazında düşüşün nedenleri/ })).toBeInTheDocument()
    const form = composer().closest("form") ?? document.body
    expect(within(form).getByText("Proje: Çeyrek satış raporu")).toBeInTheDocument()
    expect(within(form).queryByRole("button", { name: "Kiminle konuşacağını seç" })).toBeNull()
  })

  it("proje çipinin yanında kişinin düşünme seçimi (GDS)", async () => {
    stubApi(
      routes({
        "/models": [
          {
            role: "strong",
            name: "hisar-qwen4-35b-a3b",
            context: 65536,
            reasoning: { levels: ["none", "high"], default: "none", suggested: "high" },
          },
        ],
        "/chat-preferences": { reasoning_effort: "high" },
      })
    )
    await renderRoute(PAGE, MEMBER)
    expect(await screen.findByRole("button", { name: "Düşünme: Yüksek" })).toBeInTheDocument()
    expect(screen.getByText("Proje: Çeyrek satış raporu")).toBeInTheDocument()
  })
})

describe("Proje sayfası › uzun talimat (PPY)", () => {
  const LONG = Array.from({ length: 40 }, (_, i) => `${i + 1}. kural: kısa yaz.`).join("\n")

  it("Tümünü oku: talimatın tamamı pencerede, Esc'te odak düğmeye döner", async () => {
    stubApi(routes({ [`/projects/${PID}`]: project({ instructions: LONG }) }))
    await renderRoute(PAGE, MEMBER)
    expect(await screen.findByText(/\/ 20\.000 karakter/)).toBeInTheDocument()
    const open = screen.getByRole("button", { name: "Tümünü oku" })
    await userEvent.click(open)
    const dialog = await screen.findByRole("dialog", { name: "Proje talimatı" })
    expect(within(dialog).getByRole("region", { name: "Proje talimatı" }).textContent).toBe(LONG)
    await userEvent.keyboard("{Escape}")
    await waitFor(() => expect(open).toHaveFocus())
  })

  it("kısa talimatta Tümünü oku yok", async () => {
    stubApi(routes())
    await renderRoute(PAGE, MEMBER)
    expect(await screen.findByText(/Tabloları bölge sırasıyla ver/)).toBeInTheDocument()
    expect(screen.queryByRole("button", { name: "Tümünü oku" })).toBeNull()
  })
})

describe("Proje › 404, 403 ve kapalı kurum", () => {
  it("404: varlığı ele vermeyen metin, kurum yöneticiliğini anar", async () => {
    stubApi(routes({ [`/projects/${PID}`]: apiError(404, "project_not_found") }))
    await renderRoute(PAGE, MEMBER)
    expect(await screen.findByRole("heading", { name: "Proje bulunamadı" })).toBeInTheDocument()
    expect(
      screen.getByText(/silinmiş olabilir ya da seninle paylaşılmıyor.*kurum yöneticiliği tek başına yetmez/)
    ).toBeInTheDocument()
  })

  it("404'te Projelerime dön: Tüm projeler, adres geçmişte yerini bırakır (geri tuşu bulunmayan projeye dönmez)", async () => {
    stubApi(routes({ [`/projects/${PID}`]: apiError(404, "project_not_found") }))
    const { router } = await renderRoute(PAGE, MEMBER)
    const back = await screen.findByRole("button", { name: "Projelerime dön" })
    const length = router.history.length
    await userEvent.click(back)
    await waitFor(() => expect(router.state.location.pathname).toBe("/projects"))
    expect(router.history.length).toBe(length)
  })

  it("403 projects_disabled: projelerin silinmediğini söyler", async () => {
    stubApi(routes({ [`/projects/${PID}`]: apiError(403, "projects_disabled") }))
    await renderRoute(PAGE, MEMBER)
    expect(await screen.findByRole("heading", { name: "Projeler kurumunda kapalı" })).toBeInTheDocument()
    expect(screen.getByText(/Projelerin silinmedi/)).toBeInTheDocument()
  })

  it("kısıt 0: adres 403 ekranı, proje isteği atılmaz", async () => {
    const fetch = stubApi(routes({ "/tenants/me": { ...TENANT, limits: limits({ projects_per_user: 0 }) } }))
    await renderRoute(PAGE, MEMBER)
    expect(await screen.findByRole("heading", { name: "Projeler kurumunda kapalı" })).toBeInTheDocument()
    expect(asksProjects(fetch)).toBe(false)
  })

  it.each(["/tenants/me", "/assistants", "/tenants/me/general-assistant"])(
    "%s yüklenmeden kapalı ekranı çizilmez: iskelet",
    async (path) => {
      stubApi(routes({ [path]: PENDING }))
      await renderRoute(PAGE, MEMBER)
      const main = await content()
      expect(await main.findByRole("status")).toHaveTextContent("Yükleniyor…")
      expect(main.queryByText(/kurumunda kapalı/)).toBeNull()
    }
  )
})

describe("Proje › kurumda genel sohbet kapalı", () => {
  it("proje adresi nedeni genel sohbet olan ekranı gösterir; düğme kurumun asistanına, proje isteği yok", async () => {
    const fetch = stubApi(generalOff())
    const { router } = await renderRoute(PAGE, MEMBER)
    expect(await screen.findByRole("heading", { name: "Genel sohbet kurumunda kapalı" })).toBeInTheDocument()
    expect(screen.queryByText("Projeler kurumunda kapalı")).toBeNull()
    expect(asksProjects(fetch)).toBe(false)
    await userEvent.click(screen.getByRole("button", { name: "Sohbete dön" }))
    await waitFor(() => expect(router.state.location.pathname).toBe("/chat"))
    expect(router.state.location.search).toMatchObject({ assistant: "a1" })
  })

  it("kurumda asistan da yoksa dönüş düğmesi yok (kapalı genel sohbete gönderilmez)", async () => {
    stubApi(generalOff({ "/assistants": [] }))
    await renderRoute(PAGE, MEMBER)
    expect(await screen.findByRole("heading", { name: "Genel sohbet kurumunda kapalı" })).toBeInTheDocument()
    expect(screen.queryByRole("button", { name: "Sohbete dön" })).toBeNull()
  })
})

describe("Proje › silme onayı", () => {
  it("yalnızca kendi sohbet sayınla uyarır; vazgeçince bir şey silinmez", async () => {
    const fetch = stubApi(routes({ [`/projects/${PID}`]: project({ conversation_count: 3 }) }))
    await renderRoute(PAGE, MEMBER)
    await userEvent.click(await screen.findByRole("button", { name: "Sil" }))
    const dialog = await screen.findByRole("alertdialog")
    expect(within(dialog).getByText("“Çeyrek satış raporu” silinsin mi?")).toBeInTheDocument()
    expect(
      within(dialog).getByText(/2 hazır prompt ve senin bu projedeki 3 sohbetin kalıcı olarak silinir/)
    ).toBeInTheDocument()
    expect(within(dialog).getByRole("button", { name: "Projeyi ve 3 sohbetimi sil" })).toBeInTheDocument()
    expect(within(dialog).queryByText(/Paylaştığın kişiler/)).toBeNull()
    await userEvent.click(within(dialog).getByRole("button", { name: "Vazgeç" }))
    expect(methods(fetch)).not.toContain("DELETE")
  })
})
