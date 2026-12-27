/** Ayarlar › Kurum › Sunum şablonları (SM adım 14): dört durum gerçek rota ağacıyla; yükleme hatası kutusu, istemci
 * ön denetimi, izinsiz kullanıcıda panel yok. Kurumda sunum hazırlama anahtarı (GY 9c): dört durum, PUT gövdesi,
 * `/tenants/me` yenilenmesi, kurulum kapalıyken pasif, kodla .pptx notu. */
import { fireEvent, screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, describe, expect, it, vi } from "vitest"

import { PENDING, apiError, content, me, renderRoute, stubApi } from "@/test/app-router"

const ADMIN = me(["docgen.templates.manage"], {
  features: { browser: false, chat_streaming: true, code_exec: true, semantic_guard: false, presentations: true },
})
const OFF = me(["docgen.templates.manage"], {
  features: { browser: false, chat_streaming: true, code_exec: true, semantic_guard: false, presentations: false },
})
const PAGE = "/settings?section=org"
const LIST = "/presentation-templates"
const TENANT = "/tenants/me"

const template = (over: object = {}) => ({
  id: "11111111-1111-4111-8111-111111111111",
  name: "Kurum şablonu 2026",
  is_default: true,
  has_logo: true,
  size: 1258291,
  layouts: { covered: 12, total: 12, missing: [] },
  created_by: "ayse@ornek.com",
  created_at: "2026-12-16T09:00:00Z",
  updated_at: "2026-12-16T09:00:00Z",
  ...over,
})

/** Yükleme XHR ile (ilerleme); sahte istek verilen durum ve gövdeyle döner (`next`: sonraki yanıtlar, sonuncusu kalır;
 * `keys`: giden Idempotency-Key'ler). */
function stubUpload(
  status: number,
  body: unknown,
  { next = [], keys = [] }: { next?: [number, unknown][]; keys?: string[] } = {}
) {
  const sent: { method: string; url: string }[] = []
  const replies: [number, unknown][] = [[status, body], ...next]
  vi.stubGlobal(
    "XMLHttpRequest",
    class {
      status = 0
      responseText = ""
      upload = { onprogress: null }
      onload: (() => void) | null = null
      private method = ""
      private url = ""
      open(method: string, url: string) {
        this.method = method
        this.url = url
      }
      setRequestHeader(name: string, value: string) {
        if (name === "Idempotency-Key") keys.push(value)
      }
      send() {
        sent.push({ method: this.method, url: this.url })
        const [code, payload] = replies[Math.min(sent.length, replies.length) - 1]
        this.status = code
        this.responseText = JSON.stringify(payload)
        queueMicrotask(() => this.onload?.())
      }
    }
  )
  return sent
}
const pptx = (name = "Bütçe-2027.pptx", size = 1024) =>
  new File([new Uint8Array(size)], name, {
    type: "application/vnd.openxmlformats-officedocument.presentationml.presentation",
  })
const fileInput = () => {
  const input = document.querySelector<HTMLInputElement>('input[type="file"][accept=".pptx,.potx"]')
  if (!input) throw new Error("dosya alanı yok")
  return input
}

afterEach(() => vi.unstubAllGlobals())

describe("Ayarlar › Sunum şablonları", () => {
  it("yükleniyor: başlık ve iskelet", async () => {
    stubApi({ [LIST]: PENDING, [TENANT]: PENDING })
    await renderRoute(PAGE, ADMIN)
    const page = await content()
    expect(await page.findByRole("heading", { level: 2, name: "Sunum şablonları" })).toBeInTheDocument()
    // Kurum anahtarı ve şablon listesi ayrı iskeletle
    const loading = page.getAllByRole("status")
    expect(loading).toHaveLength(2)
    for (const el of loading) expect(el).toHaveTextContent("Yükleniyor…")
  })

  it("boş: Hisar şablonunu söyler ve ilk şablonu yüklemeye yönlendirir", async () => {
    stubApi({ [LIST]: [], [TENANT]: PENDING })
    await renderRoute(PAGE, ADMIN)
    expect(await screen.findByText(/Henüz kurum şablonu yok; sunumlar Hisar şablonuyla çiziliyor/)).toBeInTheDocument()
    expect(screen.getByRole("button", { name: "İlk şablonunu yükle" })).toBeEnabled()
  })

  it("hata: Türkçe mesaj ve tekrar dene", async () => {
    stubApi({ [LIST]: apiError(403, "forbidden"), [TENANT]: PENDING })
    await renderRoute(PAGE, ADMIN)
    const alert = await screen.findByRole("alert")
    expect(alert).toHaveTextContent("Bu işlem için yetkin yok")
    expect(within(alert).getByRole("button", { name: "Tekrar dene" })).toBeInTheDocument()
  })

  it("dolu: tablo, yerleşimler, yükleyen, varsayılan rozeti, logo ve satır işlemleri", async () => {
    const dark = template({
      id: "2",
      name: "Satış (koyu)",
      is_default: false,
      has_logo: false,
      layouts: { covered: 10, total: 12, missing: ["timeline", "kpis"] },
      created_by: null,
    })
    stubApi({ [LIST]: [template(), dark] })
    await renderRoute(PAGE, ADMIN)
    const table = await screen.findByRole("table")
    const rows = within(table).getAllByRole("row")
    expect(within(rows[1]).getByText("Kurum şablonu 2026")).toBeInTheDocument()
    expect(within(rows[1]).getByText("Varsayılan")).toBeInTheDocument()
    expect(within(rows[1]).getByText("1,2 MB")).toBeInTheDocument()
    expect(within(rows[1]).getByText("12 / 12")).toBeInTheDocument()
    expect(within(rows[1]).getByText("ayse@ornek.com")).toBeInTheDocument()
    expect(within(rows[2]).getByText("10 / 12 · Zaman çizelgesi, KPI kartları yok")).toBeInTheDocument()
    expect(within(rows[2]).getByText("—")).toBeInTheDocument()
    expect(within(rows[2]).queryByText("Varsayılan")).toBeNull()
    expect(within(rows[2]).getByText("Yok")).toBeInTheDocument()

    const user = userEvent.setup()
    await user.click(screen.getByRole("button", { name: "Satış (koyu) işlemleri" }))
    expect(await screen.findByRole("menuitem", { name: "Varsayılan yap" })).toBeInTheDocument()
    expect(screen.getByRole("menuitem", { name: "Logo yükle" })).toBeInTheDocument()
    expect(screen.queryByRole("menuitem", { name: "Logoyu kaldır" })).toBeNull()
  })

  it("makrolu dosya: sunucunun reddi hata kutusunda Türkçe", async () => {
    stubApi({ [LIST]: [template()] })
    const sent = stubUpload(422, { error: { code: "template_macro", message: "x", request_id: "r" } })
    await renderRoute(PAGE, ADMIN)
    await screen.findByRole("table")
    fireEvent.change(fileInput(), { target: { files: [pptx()] } })
    expect(await screen.findByText(/Şablonda makro var/)).toBeInTheDocument()
    expect(sent).toEqual([{ method: "POST", url: "/api/presentation-templates" }])
  })

  it("aynı dosya cevapsız kalınca aynı anahtarla gider; dosya değişince, yüklenince ve kesin redde yeni anahtar", async () => {
    stubApi({ [LIST]: [template()], [TENANT]: PENDING })
    const refused = { error: { code: "template_macro", message: "x" } }
    const keys: string[] = []
    const next: [number, unknown][] = [
      [503, null],
      [201, template()],
      [422, refused],
      [0, null],
    ]
    const sent = stubUpload(0, null, { next, keys })
    await renderRoute(PAGE, ADMIN)
    await screen.findByRole("table")
    const upload = async (file: File) => {
      const before = sent.length
      fireEvent.change(fileInput(), { target: { files: [file] } })
      await waitFor(() => expect(sent).toHaveLength(before + 1))
      await waitFor(() => expect(screen.queryByRole("button", { name: "Yükleniyor…" })).toBeNull())
    }
    const file = pptx()
    for (let i = 0; i < 5; i++) await upload(file)
    await upload(pptx("Baska.pptx"))
    const [lost, retry, done, afterDone, afterRefusal, other] = keys
    expect([retry, done]).toEqual([lost, lost])
    expect(new Set([lost, afterDone, afterRefusal, other]).size).toBe(4)
  })

  it("yanlış tür ve sınırı aşan dosya gönderilmeden reddedilir", async () => {
    stubApi({ [LIST]: [template()] })
    const sent = stubUpload(201, template())
    await renderRoute(PAGE, ADMIN)
    await screen.findByRole("table")
    fireEvent.change(fileInput(), { target: { files: [pptx("Bütçe-2027.pptm")] } })
    expect(await screen.findByText("Yalnızca .pptx ya da .potx şablon dosyası yüklenir.")).toBeInTheDocument()
    fireEvent.change(fileInput(), { target: { files: [pptx("büyük.pptx", 21 * 1024 * 1024)] } })
    expect(await screen.findByText(/20 MB sınırını aşıyor/)).toBeInTheDocument()
    expect(sent).toEqual([])
  })

  it("motor kapalı, boş liste: not ve pasif yükleme; hata kutusu yok", async () => {
    stubApi({ [LIST]: [], [TENANT]: PENDING })
    await renderRoute(PAGE, OFF)
    expect(await screen.findByText(/Henüz kurum şablonu yok/)).toBeInTheDocument()
    const note = screen.getByText(/Sunum motoru bu kurulumda henüz kapalı/)
    const button = screen.getByRole("button", { name: "İlk şablonunu yükle" })
    expect(button).toBeDisabled()
    expect(button).toHaveAccessibleDescription(note.textContent ?? "")
    expect(screen.queryByRole("alert")).toBeNull()
  })

  it("motor kapalı, dolu liste: tablo görünür, yükleme pasif ve dosya gönderilmez", async () => {
    stubApi({ [LIST]: [template()] })
    const sent = stubUpload(201, template())
    await renderRoute(PAGE, OFF)
    expect(await screen.findByRole("table")).toBeInTheDocument()
    expect(screen.getByRole("button", { name: "Şablon yükle" })).toBeDisabled()
    expect(screen.queryByRole("alert")).toBeNull()
    fireEvent.change(fileInput(), { target: { files: [pptx()] } })
    await Promise.resolve()
    expect(sent).toEqual([])
  })

  it("motor kapalı, gerçek liste hatası: hata kutusu yine görünür", async () => {
    stubApi({ [LIST]: apiError(403, "forbidden"), [TENANT]: PENDING })
    await renderRoute(PAGE, OFF)
    expect(await screen.findByRole("alert")).toHaveTextContent("Bu işlem için yetkin yok")
  })

  it("izinsiz kullanıcı paneli görmez", async () => {
    stubApi({ [LIST]: [template()] })
    await renderRoute(PAGE, me(["platform.settings.manage"]))
    expect(await screen.findByRole("heading", { level: 1, name: "Ayarlar" })).toBeInTheDocument()
    expect(screen.queryByRole("heading", { name: "Sunum şablonları" })).toBeNull()
  })
})

describe("Ayarlar › Sunum şablonları › Kurumda sunum hazırlama (GY 9c)", () => {
  const SETTING = "/tenants/me/presentations"
  const SWITCH = { name: "Kurumda sunum hazırlama" }
  const tenant = (allowed: 0 | 1) => ({ limits: { presentations_allowed: allowed } })
  const putBody = (fetch: ReturnType<typeof stubApi>) => {
    const call = fetch.mock.calls.find(
      ([url, init]: unknown[]) => String(url).endsWith(SETTING) && (init as RequestInit | undefined)?.method === "PUT"
    ) as [string, RequestInit] | undefined
    return call ? (JSON.parse(String(call[1].body)) as unknown) : undefined
  }
  const tenantGets = (fetch: ReturnType<typeof stubApi>) =>
    fetch.mock.calls.filter(
      ([url, init]: unknown[]) => String(url).endsWith(TENANT) && (init as RequestInit | undefined)?.method !== "PUT"
    ).length

  it("hata: kurum okunamazsa Türkçe mesaj ve tekrar dene; şablon listesi yine görünür", async () => {
    stubApi({ [LIST]: [template()], [TENANT]: apiError(500, "internal") })
    await renderRoute(PAGE, ADMIN)
    const alert = await screen.findByRole("alert")
    expect(within(alert).getByRole("button", { name: "Tekrar dene" })).toBeInTheDocument()
    expect(screen.queryByRole("switch", SWITCH)).toBeNull()
    expect(await screen.findByRole("table")).toBeInTheDocument()
  })

  it("dolu: açık, kodla .pptx notu; kapatıp gerekçesiz kaydedince gövde yalnız allowed ve /tenants/me yenilenir", async () => {
    let allowed: 0 | 1 = 1
    const fetch = stubApi({
      [LIST]: [template()],
      [TENANT]: () => tenant(allowed),
      [SETTING]: () => {
        allowed = 0
        return { allowed: false }
      },
    })
    await renderRoute(PAGE, ADMIN)
    const toggle = await screen.findByRole("switch", SWITCH)
    expect(toggle).toBeChecked()
    expect(toggle).toBeEnabled()
    expect(
      screen.getByText(
        "Bu anahtar kodla üretilen dosyaları kapsamaz: kod çalıştırma açık asistanlar kodla dosya (.pptx dahil) üretebilir; onu kod çalıştırma anahtarı kapatır."
      )
    ).toBeInTheDocument()
    expect(screen.queryByRole("button", { name: "Kaydet" })).toBeNull()
    const before = tenantGets(fetch)

    const user = userEvent.setup()
    await user.click(toggle)
    expect(toggle).toHaveAccessibleDescription(/Kapalı. Hiçbir asistan sunum hazırlamaz/)
    await user.click(screen.getByRole("button", { name: "Kaydet" }))

    await waitFor(() => expect(putBody(fetch)).toEqual({ allowed: false }))
    await waitFor(() => expect(tenantGets(fetch)).toBeGreaterThan(before))
    expect(await screen.findByRole("switch", SWITCH)).not.toBeChecked()
    await waitFor(() => expect(screen.queryByRole("button", { name: "Kaydet" })).toBeNull())
  })

  it("kapalıyken açıp gerekçeyle kaydedince gövdede gerekçe; gerekçe 300 karakteri aşarsa gönderilmez", async () => {
    const fetch = stubApi({ [LIST]: [], [TENANT]: tenant(0), [SETTING]: { allowed: true } })
    await renderRoute(PAGE, ADMIN)
    const toggle = await screen.findByRole("switch", SWITCH)
    expect(toggle).not.toBeChecked()
    const user = userEvent.setup()
    await user.click(toggle)
    const reason = screen.getByRole("textbox", { name: "Gerekçe (isteğe bağlı)" })
    fireEvent.change(reason, { target: { value: "x".repeat(301) } })
    await user.click(screen.getByRole("button", { name: "Kaydet" }))
    expect(await screen.findByText("En fazla 300 karakter.")).toBeInTheDocument()
    expect(putBody(fetch)).toBeUndefined()

    fireEvent.change(reason, { target: { value: "  Pilot sunumlar  " } })
    await user.click(screen.getByRole("button", { name: "Kaydet" }))
    await waitFor(() => expect(putBody(fetch)).toEqual({ allowed: true, reason: "Pilot sunumlar" }))
  })

  it("sunucu reddi formun altında Türkçe", async () => {
    stubApi({ [LIST]: [], [TENANT]: tenant(1), [SETTING]: apiError(403, "forbidden") })
    await renderRoute(PAGE, ADMIN)
    const user = userEvent.setup()
    await user.click(await screen.findByRole("switch", SWITCH))
    await user.click(screen.getByRole("button", { name: "Kaydet" }))
    expect(await screen.findByText(/Bu işlem için yetkin yok/)).toBeInTheDocument()
  })

  it("motor kapalı: anahtar pasif, kurulum notuna bağlı", async () => {
    stubApi({ [LIST]: [], [TENANT]: tenant(1) })
    await renderRoute(PAGE, OFF)
    const toggle = await screen.findByRole("switch", SWITCH)
    expect(toggle).toBeDisabled()
    expect(toggle).toHaveAccessibleDescription(/Sunum motoru bu kurulumda henüz kapalı/)
  })
})
