/** Projenin hazır prompt'ları (PPY Kabul 2): listede ve "+" menüsünde dört durum, yazma alanına koyma, ekleme,
 * düzenleme, silme ve sınır. */
import { fireEvent, screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, describe, expect, it, vi } from "vitest"

import { apiError, PENDING, renderRoute, stubApi, type Routes } from "@/test/app-router"
import { CID, GENERAL, limits, MEMBER, PID, PROMPTS, routes, TENANT } from "./projects.fixture"

const PAGE = `/projects/${PID}`
const LIST = `${PAGE}/prompts`
const FIRST = `${LIST}/${PROMPTS[0].id}`
const EMPTY = /Hazır prompt yok\. Sık sorduğun/
const composer = () => screen.getByRole("textbox", { name: "Mesajın" })
const card = async () => within(await screen.findByRole("region", { name: "Hazır prompt'lar" }))
const openMenu = async () => {
  await userEvent.click(await screen.findByRole("button", { name: "Ekle" }))
  return within(await screen.findByRole("menu"))
}

const NARROW = { addEventListener: () => {}, removeEventListener: () => {} }

interface Call {
  method: string
  path: string
  body: unknown
}
/** Okumalar `stubApi`'den; yazmalar (POST / PATCH / DELETE) kaydedilir ve `reply` ile cevaplanır. */
function stubWrites(reads: Routes, reply: () => { status: number; body?: unknown }) {
  const calls: Call[] = []
  const fetch = stubApi(reads)
  const read = fetch.getMockImplementation()
  vi.stubGlobal("fetch", (url: string, init?: RequestInit) => {
    if (!init?.method || init.method === "GET") return read?.(url)
    calls.push({
      method: init.method,
      path: url.replace(/^.*\/api/, ""),
      body: init.body ? JSON.parse(String(init.body)) : undefined,
    })
    const { status, body } = reply()
    return Promise.resolve(
      new Response(status === 204 ? null : JSON.stringify(body), {
        status,
        headers: { "content-type": "application/json" },
      })
    )
  })
  return calls
}
const withLimits = (over: Record<string, number>): Routes => ({ "/tenants/me": { ...TENANT, limits: limits(over) } })

afterEach(() => {
  sessionStorage.clear() // yazılan taslak sekmede saklanır
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

describe("Hazır prompt'lar › proje sayfasındaki liste, dört durum", () => {
  it("yükleniyor: iskelet, Ekle pasif", async () => {
    stubApi(routes({ [LIST]: PENDING }))
    await renderRoute(PAGE, MEMBER)
    const list = await card()
    expect(list.getByRole("status")).toHaveTextContent("Yükleniyor…")
    expect(list.getByRole("button", { name: "Prompt ekle" })).toBeDisabled()
  })

  it("boş: ne yapılacağını söyler, Ekle açık", async () => {
    stubApi(routes({ [LIST]: [] }))
    await renderRoute(PAGE, MEMBER)
    const list = await card()
    expect(await list.findByText(EMPTY)).toBeInTheDocument()
    expect(list.getByRole("button", { name: "Prompt ekle" })).toBeEnabled()
  })

  it("hata: Türkçe mesaj, tekrar deneyince liste gelir; yazma alanı çalışır", async () => {
    let failed = false
    stubApi(routes({ [LIST]: () => (failed ? PROMPTS : ((failed = true), apiError(500, "internal_error"))) }))
    await renderRoute(PAGE, MEMBER)
    const list = await card()
    const alert = await list.findByRole("alert")
    expect(composer()).toBeEnabled()
    await userEvent.click(within(alert).getByRole("button", { name: "Tekrar dene" }))
    expect(await list.findByRole("button", { name: /^Bölge özeti/ })).toBeInTheDocument()
  })

  it("dolu: ad ve metnin başı, düzenle ve sil", async () => {
    stubApi(routes())
    await renderRoute(PAGE, MEMBER)
    const list = await card()
    expect(await list.findByRole("button", { name: /^Bölge özeti/ })).toHaveTextContent("[Dönem] satışlarını")
    expect(list.getByRole("button", { name: "“Bölge özeti” prompt'unu düzenle" })).toBeInTheDocument()
    expect(list.getByRole("button", { name: "“Risk listesi” prompt'unu sil" })).toBeInTheDocument()
    expect(list.queryByText(/sınırı doldu/)).toBeNull()
  })

  it("dar ekranda liste sayfayı uzatınca açılışta aşağı kaydırılmaz (başlık görünür kalır)", async () => {
    const scroll = vi.fn()
    vi.stubGlobal("matchMedia", (q: string) => ({ ...NARROW, matches: q.includes("max-width"), media: q }))
    const before = Element.prototype.scrollIntoView
    Element.prototype.scrollIntoView = scroll
    try {
      stubApi(routes())
      await renderRoute(PAGE, MEMBER)
      expect(await (await card()).findByRole("button", { name: /^Bölge özeti/ })).toBeInTheDocument()
      expect(scroll).not.toHaveBeenCalled()
    } finally {
      Element.prototype.scrollIntoView = before
    }
  })

  it("proje bulunamazsa prompt isteği atılmaz", async () => {
    const fetch = stubApi(routes({ [PAGE]: apiError(404, "project_not_found") }))
    await renderRoute(PAGE, MEMBER)
    expect(await screen.findByRole("heading", { name: "Proje bulunamadı" })).toBeInTheDocument()
    expect(fetch.mock.calls.some(([url]) => url.includes("/prompts"))).toBe(false)
  })
})

describe("Hazır prompt'lar › yazma alanına koyma", () => {
  it("listeden: boş alana gelir, odak alana geçer, gönderilmez", async () => {
    const calls = stubWrites(routes(), () => ({ status: 500 }))
    await renderRoute(PAGE, MEMBER)
    await userEvent.click(await (await card()).findByRole("button", { name: /^Risk listesi/ }))
    await waitFor(() => expect(composer()).toHaveValue("Ekteki raporun üç riskini yaz."))
    expect(composer()).toHaveFocus()
    expect(calls).toEqual([])
    expect(screen.getByRole("button", { name: "Gönder" })).toBeEnabled()
  })

  it("listeden: yazılmış metni silmez, sonuna eklenir", async () => {
    stubApi(routes())
    await renderRoute(PAGE, MEMBER)
    const pick = await (await card()).findByRole("button", { name: /^Risk listesi/ })
    await userEvent.type(composer(), "Önce tabloya bak. ")
    await userEvent.click(pick)
    await waitFor(() => expect(composer()).toHaveValue("Önce tabloya bak.\n\nEkteki raporun üç riskini yaz."))
  })

  it('"+" menüsünden, dosya ekleme kapalıyken: klavyeyle seçilir, yazıyı silmez, gönderilmez, odak alana', async () => {
    const calls = stubWrites(routes(), () => ({ status: 500 }))
    await renderRoute(PAGE, MEMBER)
    await (await card()).findByRole("button", { name: /^Bölge özeti/ })
    await userEvent.type(composer(), "Kısa tut.")
    screen.getByRole("button", { name: "Ekle" }).focus()
    await userEvent.keyboard("{Enter}")
    const group = within(await screen.findByRole("group", { name: "Hazır prompt'lar" }))
    expect(group.getAllByRole("menuitem")).toHaveLength(2)
    expect(screen.queryByRole("menuitem", { name: /^Dosya/ })).toBeNull()
    await userEvent.keyboard("{ArrowDown}{Enter}")
    await waitFor(() => expect(screen.queryByRole("menu")).toBeNull())
    expect(composer()).toHaveValue("Kısa tut.\n\nEkteki raporun üç riskini yaz.")
    expect(composer()).toHaveFocus()
    expect(calls).toEqual([])
  })

  it('dosya ekleme açıkken "+" menüsünde ikisi de var; Esc odağı düğmeye döndürür', async () => {
    stubApi(routes({ "/tenants/me/general-assistant": { ...GENERAL, file_upload: true } }))
    await renderRoute(PAGE, MEMBER)
    await (await card()).findByRole("button", { name: /^Bölge özeti/ })
    const menu = await openMenu()
    expect(menu.getByRole("menuitem", { name: /^Dosya/ })).toBeInTheDocument()
    expect(menu.getByRole("menuitem", { name: /^Bölge özeti/ })).toBeInTheDocument()
    await userEvent.keyboard("{Escape}")
    await waitFor(() => expect(screen.getByRole("button", { name: "Ekle" })).toHaveFocus())
    expect(composer()).toHaveValue("")
  })

  it('açık proje sohbetinde de "+" menüsünden seçilir', async () => {
    stubApi(routes())
    await renderRoute(`${PAGE}?conversation=${CID}`, MEMBER)
    expect(await screen.findByText("İki bölgede satış geriledi.")).toBeInTheDocument()
    await userEvent.click(await (await openMenu()).findByRole("menuitem", { name: /^Risk listesi/ }))
    await waitFor(() => expect(composer()).toHaveValue("Ekteki raporun üç riskini yaz."))
  })

  it("Sohbet ekranında (proje dışı) dosya ekleme kapalıysa menü yok, prompt isteği atılmaz", async () => {
    const fetch = stubApi(routes())
    await renderRoute("/chat?assistant=general", MEMBER)
    expect(await screen.findByRole("textbox", { name: "Mesajın" })).toBeInTheDocument()
    expect(screen.queryByRole("button", { name: "Ekle" })).toBeNull()
    expect(fetch.mock.calls.some(([url]) => url.includes("/prompts"))).toBe(false)
  })
})

describe('Hazır prompt\'lar › "+" menüsünde yükleniyor, boş, hata', () => {
  it("yükleniyor", async () => {
    stubApi(routes({ [LIST]: PENDING }))
    await renderRoute(PAGE, MEMBER)
    expect((await openMenu()).getByRole("status")).toHaveTextContent("Yükleniyor…")
  })

  it("boş: nereden ekleneceğini söyler", async () => {
    stubApi(routes({ [LIST]: [] }))
    await renderRoute(PAGE, MEMBER)
    await (await card()).findByText(EMPTY)
    expect((await openMenu()).getByText(/Proje sayfasından ekleyebilirsin/)).toBeInTheDocument()
  })

  it("hata: tekrar dene menüyü kapatmaz, liste gelir", async () => {
    let failed = false
    stubApi(routes({ [LIST]: () => (failed ? PROMPTS : ((failed = true), apiError(500, "internal_error"))) }))
    await renderRoute(PAGE, MEMBER)
    await (await card()).findByRole("alert")
    const menu = await openMenu()
    expect(menu.getByRole("alert")).toBeInTheDocument()
    await userEvent.click(menu.getByRole("menuitem", { name: "Tekrar dene" }))
    expect(await menu.findByRole("menuitem", { name: /^Bölge özeti/ })).toBeInTheDocument()
  })
})

describe("Hazır prompt'lar › ekleme ve düzenleme formu", () => {
  const openForm = async () => {
    const add = (await card()).getByRole("button", { name: "Prompt ekle" })
    await waitFor(() => expect(add).toBeEnabled())
    await userEvent.click(add)
    return within(await screen.findByRole("dialog", { name: "Yeni hazır prompt" }))
  }

  it("boş gönderim: iki alanın altında ileti, istek yok", async () => {
    const calls = stubWrites(routes(), () => ({ status: 500 }))
    await renderRoute(PAGE, MEMBER)
    const form = await openForm()
    await userEvent.click(form.getByRole("button", { name: "Kaydet" }))
    expect(await form.findByText("Prompt'a bir ad ver.")).toBeInTheDocument()
    expect(form.getByText("Prompt metnini yaz.")).toBeInTheDocument()
    expect(calls).toEqual([])
  })

  it("sınır tek iletininki, kurumdan: aşınca metin durur, Kaydet kapanır", async () => {
    stubApi(routes(withLimits({ chat_message_max_chars: 1000 })))
    await renderRoute(PAGE, MEMBER)
    const form = await openForm()
    const text = "a".repeat(1002)
    fireEvent.change(form.getByLabelText("Prompt metni"), { target: { value: text } })
    expect(form.getByText(/Sınırı 2 karakter aştın · 1\.002 \/ 1\.000 karakter/)).toBeInTheDocument()
    expect(form.getByLabelText("Prompt metni")).toHaveValue(text)
    expect(form.getByRole("button", { name: "Kaydet" })).toBeDisabled()
  })

  it("başarılı: kırpılmış ad ve metin gider, pencere kapanır", async () => {
    const calls = stubWrites(routes(), () => ({ status: 201, body: { ...PROMPTS[0], name: "Özet" } }))
    await renderRoute(PAGE, MEMBER)
    const form = await openForm()
    await userEvent.type(form.getByLabelText("Ad"), " Özet ")
    await userEvent.type(form.getByLabelText("Prompt metni"), "Üç cümleyle özetle.")
    await userEvent.click(form.getByRole("button", { name: "Kaydet" }))
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull())
    expect(calls).toEqual([{ method: "POST", path: LIST, body: { name: "Özet", body: "Üç cümleyle özetle." } }])
  })

  it("sınır sunucuda dolduysa formda Türkçe neden; yazılanlar durur", async () => {
    stubWrites(routes(), () => apiError(409, "project_prompt_limit_reached"))
    await renderRoute(PAGE, MEMBER)
    const form = await openForm()
    await userEvent.type(form.getByLabelText("Ad"), "Özet")
    await userEvent.type(form.getByLabelText("Prompt metni"), "Özetle.")
    await userEvent.click(form.getByRole("button", { name: "Kaydet" }))
    expect(await form.findByRole("alert")).toHaveTextContent("Bu projeye daha fazla hazır prompt eklenemiyor")
    expect(form.getByLabelText("Prompt metni")).toHaveValue("Özetle.")
  })

  it("düzenleme yalnızca değişen alanı gönderir", async () => {
    const calls = stubWrites(routes(), () => ({ status: 200, body: { ...PROMPTS[0], name: "Bölge tablosu" } }))
    await renderRoute(PAGE, MEMBER)
    await userEvent.click(await (await card()).findByRole("button", { name: "“Bölge özeti” prompt'unu düzenle" }))
    const form = within(await screen.findByRole("dialog", { name: "Hazır prompt'u düzenle" }))
    expect(form.getByLabelText("Prompt metni")).toHaveValue(PROMPTS[0].body)
    await userEvent.clear(form.getByLabelText("Ad"))
    await userEvent.type(form.getByLabelText("Ad"), "Bölge tablosu")
    await userEvent.click(form.getByRole("button", { name: "Kaydet" }))
    await waitFor(() => expect(calls).toEqual([{ method: "PATCH", path: FIRST, body: { name: "Bölge tablosu" } }]))
  })
})

describe("Hazır prompt'lar › silme ve sınır", () => {
  const askDelete = async () => {
    await userEvent.click(await (await card()).findByRole("button", { name: "“Bölge özeti” prompt'unu sil" }))
    const dialog = await screen.findByRole("alertdialog", { name: "“Bölge özeti” silinsin mi?" })
    return within(dialog)
  }

  it("vazgeçince silinmez; onaylayınca yalnız o prompt silinir", async () => {
    const calls = stubWrites(routes(), () => ({ status: 204 }))
    await renderRoute(PAGE, MEMBER)
    await userEvent.click((await askDelete()).getByRole("button", { name: "Vazgeç" }))
    expect(calls).toEqual([])
    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull())
    await userEvent.click((await askDelete()).getByRole("button", { name: "Prompt'u sil" }))
    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull())
    expect(calls).toEqual([{ method: "DELETE", path: FIRST, body: undefined }])
  })

  const FULL = withLimits({ project_prompts_max: 1 })
  it.each([
    { name: "“Prompt ekle”ye geçer", left: PROMPTS.slice(1), over: {}, at: { role: "button", name: "Prompt ekle" } },
    {
      name: "son prompt silinince “Prompt ekle”ye geçer",
      left: [],
      over: {},
      at: { role: "button", name: "Prompt ekle" },
    },
    {
      name: "Ekle pasifse kart başlığına geçer",
      left: PROMPTS.slice(1),
      over: FULL,
      at: { role: "heading", name: "Hazır prompt'lar" },
    },
  ])("silinen satırla kaybolan klavye odağı: $name", async ({ left, over, at }) => {
    let deleted = false
    const list = () => (deleted ? left : [PROMPTS[0], ...left])
    stubWrites(routes({ ...over, [LIST]: list }), () => ((deleted = true), { status: 204 }))
    await renderRoute(PAGE, MEMBER)
    const confirm = (await askDelete()).getByRole("button", { name: "Prompt'u sil" })
    confirm.focus()
    await userEvent.keyboard("{Enter}")
    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull())
    expect(screen.queryByRole("button", { name: /^Bölge özeti/ })).toBeNull()
    await waitFor(() => expect(screen.getByRole(at.role, { name: at.name })).toHaveFocus())
  })

  it("başka sekmede silinmişse onay penceresinde Türkçe neden", async () => {
    stubWrites(routes(), () => apiError(404, "project_prompt_not_found"))
    await renderRoute(PAGE, MEMBER)
    const dialog = await askDelete()
    await userEvent.click(dialog.getByRole("button", { name: "Prompt'u sil" }))
    expect(await dialog.findByRole("alert")).toHaveTextContent("Bu hazır prompt bulunamadı")
  })

  it("sınır dolunca Ekle pasif ve nedeni yazılı; var olanlar kullanılır", async () => {
    stubApi(routes(withLimits({ project_prompts_max: 2 })))
    await renderRoute(PAGE, MEMBER)
    const list = await card()
    expect(await list.findByText(/Hazır prompt sınırı doldu \(2 \/ 2\)/)).toBeInTheDocument()
    expect(list.getByRole("button", { name: "Prompt ekle" })).toBeDisabled()
    expect(list.getByRole("button", { name: /^Risk listesi/ })).toBeEnabled()
  })

  it("sınır 0 ve liste boş: eklemenin kapalı olduğunu söyler, ekle demez", async () => {
    stubApi(routes({ ...withLimits({ project_prompts_max: 0 }), [LIST]: [] }))
    await renderRoute(PAGE, MEMBER)
    const list = await card()
    expect(await list.findByText(/yeni hazır prompt eklemek kapalı/)).toBeInTheDocument()
    expect(list.queryByText(EMPTY)).toBeNull()
    expect(list.getByRole("button", { name: "Prompt ekle" })).toBeDisabled()
  })
})
