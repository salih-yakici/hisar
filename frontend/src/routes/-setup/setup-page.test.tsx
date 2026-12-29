/** Kurumun ilk kurulumu (IKK): kilit, dört adım, bekleme ekranı, yarıda kalma, 409, yükleme ve dört durum. */
import { act, fireEvent, screen, waitFor } from "@testing-library/react"
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest"

import { generalAssistantQueryOptions } from "@/features/tenant/api"
import { ApiError } from "@/lib/api-error"
import { setLanguage } from "@/lib/i18n"
import { apiError, me, PENDING, renderRoute, stubApi, type Routes } from "@/test/app-router"

const upload = vi.hoisted(() => vi.fn())
vi.mock("@/lib/api-client", async (original) => ({ ...(await original<object>()), apiUpload: upload }))

const PERMISSIONS = [
  "studio.assistants.manage",
  "platform.settings.manage",
  "knowledge.collections.manage",
  "conversations.chat.use",
  "analytics.view",
]
const ADMIN = me(PERMISSIONS)
const GENERAL = "/tenants/me/general-assistant"
const TODAY = "Kısa cevap ver."
const IDENTITY = "Sen Örnek A.Ş. kurumunun asistanısın, adın Ada. Çalışanlara günlük işlerinde yardım edersin."

const tenant = (over: object = {}) => ({
  name: "Örnek A.Ş.",
  general_assistant: true,
  general_assistant_name: null,
  general_assistant_avatar: null,
  logo: null,
  setup_state: "pending",
  limits: {},
  ...over,
})
const collection = (over: object = {}) => ({
  id: "k1",
  name: "Kurum belgeleri",
  api_access: false,
  allowed_groups: [],
  archived_at: null,
  ...over,
})
const linkedTo = (...ids: string[]) => ({ collection_ids: ids })

/** `finish`: kurulum isteğinin yanıtı; istekten sonra kurumun durumu `done` olur. */
function stub(over: Routes = {}, finish: unknown = { enabled: true, name: "Ada", avatar: null, instructions: "x" }) {
  let state = "pending"
  return stubApi({
    "/tenants/me": () => tenant({ setup_state: state }),
    [GENERAL]: { enabled: true, name: null, avatar: null, instructions: TODAY },
    [`${GENERAL}/collections`]: linkedTo(),
    [`${GENERAL}/setup`]: () => {
      state = "done"
      return finish
    },
    "/collections": [],
    ...over,
  })
}

type Fetch = ReturnType<typeof stubApi>
/** Yazma istekleri: yöntem, yol ve gövde */
const writes = (fetch: Fetch) =>
  fetch.mock.calls.flatMap((call: unknown[]) => {
    const init = call[1] as RequestInit | undefined
    if (!init?.method || init.method === "GET") return []
    return [[init.method, String(call[0]).replace(/^.*\/api/, ""), JSON.parse(String(init.body ?? "null")) as unknown]]
  })

const press = (name: string) => fireEvent.click(screen.getByRole("button", { name }))
const type = (name: string, value: string) =>
  fireEvent.change(screen.getByRole("textbox", { name }), { target: { value } })
const box = (name: string) => screen.getByRole<HTMLTextAreaElement>("textbox", { name })

async function openWizard() {
  const view = await renderRoute("/", ADMIN)
  fireEvent.click(await screen.findByRole("button", { name: "Geç" }))
  await screen.findByRole("heading", { name: "Asistanının adı ne olsun?" })
  return view
}
async function toStyle() {
  type("Adı", "Ada")
  press("Devam")
  await screen.findByRole("heading", { name: "Nasıl konuşsun?" })
}
async function skipTo(heading: string) {
  while (!screen.queryByRole("heading", { name: heading })) {
    const before = screen.getByRole("heading", { level: 1 }).textContent
    press("Şimdilik geç")
    await waitFor(() => expect(screen.getByRole("heading", { level: 1 }).textContent).not.toBe(before))
  }
}
function choose(...names: string[]) {
  const input = document.querySelector<HTMLInputElement>("input[type=file]")
  if (!input) throw new Error("dosya alanı yok")
  fireEvent.change(input, { target: { files: names.map((n) => new File(["x"], n)) } })
}

beforeEach(() => {
  upload.mockResolvedValue({ document: { id: "d1" }, unchanged: false, replaced: false })
})
afterEach(async () => {
  vi.unstubAllGlobals()
  vi.clearAllMocks()
  sessionStorage.clear()
  await act(() => setLanguage("tr"))
})

describe("kilit", () => {
  it("kurulum bitmemişse yönetici her adresten açılışa gelir", async () => {
    stub()
    const { router } = await renderRoute("/collections", ADMIN)
    expect(await screen.findByText("Hoş geldin")).toBeInTheDocument()
    expect(router.state.location.pathname).toBe("/setup")
    expect(screen.getByRole("button", { name: "Çıkış yap" })).toBeInTheDocument()
  })

  it("üye ve izni eksik yönetici bekleme ekranını görür", async () => {
    for (const permissions of [["conversations.chat.use"], PERMISSIONS.slice(1)]) {
      stub()
      const { unmount } = await renderRoute("/chat", me(permissions))
      expect(await screen.findByRole("heading", { name: "Kurulum tamamlanmadı" })).toBeInTheDocument()
      expect(screen.queryByRole("textbox")).toBeNull()
      unmount()
    }
  })

  it("yönetici bitirince üye kendiliğinden Sohbet'e geçer", async () => {
    let state = "pending"
    stub({ "/tenants/me": () => tenant({ setup_state: state }) })
    const { router, queryClient } = await renderRoute("/chat", me(["conversations.chat.use"]))
    await screen.findByRole("heading", { name: "Kurulum tamamlanmadı" })
    state = "done"
    await act(() => queryClient.refetchQueries())
    await waitFor(() => expect(router.state.location.pathname).toBe("/chat"))
  })

  it("var olan kurum ve durumu okunamayan kurum kilitlenmez; /setup portala döner", async () => {
    for (const reply of [tenant({ setup_state: "done" }), apiError(500, "internal_error")]) {
      stub({ "/tenants/me": reply })
      const { router, unmount } = await renderRoute("/setup", ADMIN)
      expect(router.state.location.pathname).toBe("/")
      unmount()
    }
  })

  it("durum geç gelirse portal açılır, gelince kurulum ekranına döner", async () => {
    let answer: (r: Response) => void = () => {}
    const fetch = stub()
    const usual = fetch.getMockImplementation()
    fetch.mockImplementation((input: string) =>
      input.endsWith("/tenants/me") ? new Promise((resolve) => (answer = resolve)) : usual!(input)
    )
    const { router } = await renderRoute("/", ADMIN)
    expect(router.state.location.pathname).toBe("/")
    await act(async () => answer(new Response(JSON.stringify(tenant()), { status: 200 })))
    await waitFor(() => expect(router.state.location.pathname).toBe("/setup"))
  })
})

describe("form açılırken", () => {
  it("yükleniyor: form yok; hata: Türkçe mesaj ve tekrar dene", async () => {
    stub({ [GENERAL]: PENDING })
    const { unmount } = await renderRoute("/setup", ADMIN)
    fireEvent.click(await screen.findByRole("button", { name: "Geç" }))
    expect(screen.queryByRole("textbox")).toBeNull()
    expect(screen.queryByRole("alert")).toBeNull()
    unmount()

    stub({ [GENERAL]: apiError(500, "internal_error") })
    await renderRoute("/setup", ADMIN)
    fireEvent.click(await screen.findByRole("button", { name: "Geç" }))
    expect(await screen.findByRole("alert")).toHaveTextContent("Beklenmeyen bir hata oluştu")
    expect(screen.getByRole("button", { name: "Tekrar dene" })).toBeInTheDocument()
  })
})

describe("adımlar", () => {
  it("talimat arka planda yeniden okunurken hata alırsa form yerinde kalır", async () => {
    let broken = false
    const general = { enabled: true, name: null, avatar: null, instructions: TODAY }
    stub({ [GENERAL]: () => (broken ? apiError(500, "internal_error") : general) })
    const { queryClient } = await openWizard()
    const name = screen.getByRole("textbox", { name: "Adı" })
    broken = true
    const { queryKey } = generalAssistantQueryOptions
    await act(async () => {
      await queryClient.refetchQueries({ queryKey, exact: true })
      await new Promise((resolve) => setTimeout(resolve)) // sorgu bildirimi bir sonraki turda çizilir
    })
    expect(queryClient.getQueryState(queryKey)?.status).toBe("error")
    expect(screen.queryByRole("alert")).toBeNull()
    expect(name).toBeInTheDocument()
  })

  it("ad ve kimlik zorunlu; dokunulmayan kimlik yeni adla yenilenir, dokunulan kalır", async () => {
    stub()
    await openWizard()
    press("Devam")
    expect(await screen.findByText("Devam etmek için bir ad yaz.")).toBeInTheDocument()
    type("Adı", "Ada")
    expect(box("Kimliği ve görevi")).toHaveValue(IDENTITY)
    type("Kimliği ve görevi", "")
    press("Devam")
    expect(await screen.findByText("Asistanın kim olduğunu bir cümleyle yaz.")).toBeInTheDocument()
    type("Kimliği ve görevi", "Benim cümlem.")
    type("Adı", "Eda")
    expect(box("Kimliği ve görevi")).toHaveValue("Benim cümlem.")
  })

  it("geçilen adımlar bir şey değiştirmez: talimat ekrandaki kimlik ve kurumun bugünkü metni", async () => {
    const fetch = stub()
    const { router } = await openWizard()
    await toStyle()
    expect(screen.queryByRole("radio", { checked: true })).toBeNull()
    expect(box("Talimata eklenecek metin")).toHaveValue(TODAY)
    fireEvent.click(screen.getByRole("radio", { name: /Samimi/ }))
    expect(box("Talimata eklenecek metin").value).toContain("Samimi ve sade")
    await skipTo("Ada hazır")
    press("Kurulumu bitir")
    expect(await screen.findByText("Kurulum tamam")).toBeInTheDocument()
    expect(writes(fetch)).toEqual([
      ["POST", `${GENERAL}/setup`, { name: "Ada", instructions: `${IDENTITY}\n${TODAY}`, avatar: null }],
    ])
    expect(Object.keys(sessionStorage).filter((key) => key.includes("setup"))).toEqual([])
    await waitFor(() => expect(router.state.location.pathname).toBe("/chat"), { timeout: 6000 })
  }, 15_000)

  it("yenileyince yazılanlar ve adım durur, açılış geçilir", async () => {
    stub()
    const { unmount } = await openWizard()
    await toStyle()
    type("Talimata eklenecek metin", "Kendi üslubum.")
    unmount()
    await renderRoute("/", ADMIN)
    expect(await screen.findByRole("heading", { name: "Nasıl konuşsun?" })).toBeInTheDocument()
    expect(box("Talimata eklenecek metin")).toHaveValue("Kendi üslubum.")
  })

  it("başkası bitirmişse (409) söylenir, taslak silinir, portal açılır", async () => {
    stub({}, apiError(409, "general_setup_done"))
    const { router } = await openWizard()
    await toStyle()
    await skipTo("Ada hazır")
    press("Kurulumu bitir")
    await waitFor(() => expect(router.state.location.pathname).toBe("/"))
    expect(Object.keys(sessionStorage).filter((key) => key.includes("setup"))).toEqual([])
  })

  it("İngilizce arayüzde düğmeler İngilizce, talimata yazılan öneriler Türkçe", async () => {
    await act(() => setLanguage("en"))
    stub()
    await renderRoute("/", ADMIN)
    fireEvent.click(await screen.findByRole("button", { name: "Skip" }))
    fireEvent.change(await screen.findByRole("textbox", { name: "Name" }), { target: { value: "Ada" } })
    expect(box("Identity and role")).toHaveValue(IDENTITY)
    press("Continue")
    fireEvent.click(await screen.findByRole("radio", { name: /Formal/ }))
    expect(box("Text added to the instructions").value).toContain("Resmî bir dil kullan")
  })
})

describe("belgeler", () => {
  const LINK = `${GENERAL}/collections`
  async function toDocuments() {
    const view = await openWizard()
    await toStyle()
    await skipTo("Neyi bilsin?")
    expect(screen.getByText(/Bütün çalışanlar bu belgelerden cevap alabilir/)).toBeInTheDocument()
    return view
  }

  it("dış API'ye açık bağlı koleksiyon kullanılmaz: yenisi açılır ve bağlara eklenir", async () => {
    const all = [collection({ api_access: true })]
    const fetch = stub({ "/collections": all, [LINK]: linkedTo("k1") })
    const usual = fetch.getMockImplementation()
    fetch.mockImplementation((...args: [string, RequestInit?]) =>
      args[0].endsWith("/collections") && args[1]?.method === "POST"
        ? Promise.resolve(new Response(JSON.stringify(collection({ id: "k2", name: "Kurum belgeleri 2" }))))
        : usual!(args[0])
    )
    await toDocuments()
    choose("izin.pdf")
    await waitFor(() => expect(upload).toHaveBeenCalled())
    expect(upload.mock.calls[0][0]).toBe("/collections/k2/documents")
    expect(writes(fetch)).toEqual([
      ["POST", "/collections", { name: "Kurum belgeleri 2", api_access: false }],
      ["PUT", LINK, { collection_ids: ["k1", "k2"] }],
    ])
  })

  it("ad bu sırada alındıysa ve koleksiyon ölçüte uyuyorsa o kullanılır, ikincisi açılmaz", async () => {
    let taken = false
    const fetch = stub({
      "/collections": () => (taken ? [collection()] : []),
      [LINK]: () => linkedTo(...(taken ? ["k1"] : [])),
      "/collections/k1/archive-impact": { assistants: [] },
      "/collections/k1/documents": [],
    })
    const usual = fetch.getMockImplementation()
    fetch.mockImplementation((...args: [string, RequestInit?]) => {
      if (!args[0].endsWith("/collections") || args[1]?.method !== "POST") return usual!(args[0])
      if (taken) return Promise.resolve(new Response(JSON.stringify(collection({ id: "k2" }))))
      taken = true
      const { status, body } = apiError(409, "collection_name_taken")
      return Promise.resolve(new Response(JSON.stringify(body), { status }))
    })
    await toDocuments()
    choose("izin.pdf")
    await waitFor(() => expect(upload).toHaveBeenCalled())
    expect(upload.mock.calls[0][0]).toBe("/collections/k1/documents")
    expect(writes(fetch)).toEqual([["POST", "/collections", { name: "Kurum belgeleri", api_access: false }]])
  })

  it("kurulumun kendi koleksiyonu yeniden kullanılır; başka asistana bağlıysa kullanılmaz", async () => {
    const fetch = stub({
      "/collections": [collection({ id: "k0" }), collection({ name: "Kurum belgeleri 2" })],
      [LINK]: linkedTo("k0", "k1"),
      "/collections/k0/archive-impact": { assistants: [{ id: "a1", name: "İK" }] },
      "/collections/k1/archive-impact": { assistants: [] },
      "/collections/k1/documents": [],
    })
    await toDocuments()
    choose("izin.pdf")
    await waitFor(() => expect(upload).toHaveBeenCalled())
    expect(upload.mock.calls[0][0]).toBe("/collections/k1/documents")
    expect(writes(fetch)).toEqual([])
  })

  it("yüklenemeyen belge satırında söylenir, kurulumu engellemez", async () => {
    upload.mockRejectedValue(new ApiError(429, "rate_limited", null))
    stub({
      "/collections": [collection()],
      [LINK]: linkedTo("k1"),
      "/collections/k1/archive-impact": { assistants: [] },
      "/collections/k1/documents": [],
    })
    await toDocuments()
    choose("izin.pdf")
    await waitFor(() => expect(screen.getByText("izin.pdf").nextElementSibling).toHaveClass("text-destructive"))
    press("Devam")
    await screen.findByRole("heading", { name: "Ada hazır" })
    expect(screen.getByText("Henüz yok")).toBeInTheDocument()
    press("Kurulumu bitir")
    expect(await screen.findByText("Kurulum tamam")).toBeInTheDocument()
  })
})
