/** Ayarlar › Kurum › Sunum şablonları (SM adım 14): dört durum gerçek rota ağacıyla; yükleme hatası kutusu, istemci
 * ön denetimi, izinsiz kullanıcıda panel yok. */
import { fireEvent, screen, within } from "@testing-library/react"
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

/** Yükleme XHR ile (ilerleme); sahte istek verilen durum ve gövdeyle döner. */
function stubUpload(status: number, body: unknown) {
  const sent: { method: string; url: string }[] = []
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
      setRequestHeader() {}
      send() {
        sent.push({ method: this.method, url: this.url })
        this.status = status
        this.responseText = JSON.stringify(body)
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
    expect(page.getByRole("status")).toHaveTextContent("Yükleniyor…")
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
