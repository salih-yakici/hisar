/** Paylaş penceresi (PPY Kabul 3, 4, 6): dört durum, arama (iki harf, gecikme, klavye), yetki, tüm kurum izni, erişim
 * kaldırma onayı, sunucu hataları ve çakışma. */
import { screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest"

import { apiError, me, PENDING, renderRoute, type Routes } from "@/test/app-router"
import { MEMBER, PID, routes, stubWrites } from "./projects.fixture"

const PAGE = `/projects/${PID}`
const SHARES = `${PAGE}/shares`
const SEARCH = "/projects/share-candidates"
const ORG_OPENER = me(["conversations.chat.use", "conversations.projects.share_org"])
const CAN = { user_id: "u-can", email: "can.yildiz@ornek.com", level: "view" }
const ECE = { user_id: "u-ece", email: "ece.demir@ornek.com" }
const HUKUK = { path: "departman/hukuk", level: "edit" }
const shares = (over: Record<string, unknown> = {}) => ({
  version: 4,
  users: [CAN],
  groups: [HUKUK],
  everyone: false,
  ...over,
})
type Reply = { status: number; body?: unknown }
const FOUND: Reply = { status: 200, body: { people: [{ ...ECE }], groups: ["departman/finans"] } }

/** Aramaya `found`, kaydetmeye `save` döner; `calls`: kaydetmeler, `queries`: aranan metinler. */
function stub(reads: Routes = {}, { save, found = FOUND }: { save?: () => Reply; found?: Reply } = {}) {
  const calls = stubWrites(routes({ [SHARES]: shares(), ...reads }), (c) =>
    c.path === SEARCH ? found : (save?.() ?? { status: 200, body: shares({ version: 5 }) })
  )
  return {
    puts: () => calls.filter((c) => c.method === "PUT"),
    searches: () => calls.filter((c) => c.path === SEARCH),
  }
}
const open = async (user = MEMBER) => {
  await renderRoute(PAGE, user)
  await userEvent.click(await screen.findByRole("button", { name: "Paylaş" }))
  return within(await screen.findByRole("dialog", { name: "“Çeyrek satış raporu” projesini paylaş" }))
}
const loaded = async (user = MEMBER) => {
  const dialog = await open(user)
  await dialog.findByText("Kimler görüyor")
  return dialog
}
type Dialog = Awaited<ReturnType<typeof open>>
const input = (d: Dialog) => d.getByRole("combobox", { name: "Kişi ya da departman ekle" })
const saveButton = (d: Dialog) => d.getByRole("button", { name: "Kaydet" })
const add = async (d: Dialog, name: string) => {
  await userEvent.type(input(d), "ece")
  await userEvent.click(await d.findByRole("option", { name: new RegExp(name) }))
}

// jsdom'da yok
const scroll = Element.prototype.scrollIntoView
beforeEach(() => {
  Element.prototype.scrollIntoView = vi.fn()
})
afterEach(() => {
  Element.prototype.scrollIntoView = scroll
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

describe("Paylaş penceresi › dört durum", () => {
  it("yükleniyor: iskelet, Kaydet yok", async () => {
    stub({ [SHARES]: PENDING })
    const dialog = await open()
    expect(dialog.getByRole("status")).toHaveTextContent("Yükleniyor…")
    expect(dialog.queryByRole("button", { name: "Kaydet" })).toBeNull()
  })

  it("boş: yalnızca sahip; ne yapılacağını söyler, Kaydet pasif", async () => {
    stub({ [SHARES]: shares({ users: [], groups: [] }) })
    const dialog = await loaded()
    expect(dialog.getByText("Sen, sahibi")).toBeInTheDocument()
    expect(dialog.getByText(/Henüz kimseyle paylaşmadın/)).toBeInTheDocument()
    expect(saveButton(dialog)).toBeDisabled()
  })

  it("hata: Türkçe mesaj, tekrar deneyince liste", async () => {
    let failed = false
    stub({ [SHARES]: () => (failed ? shares() : ((failed = true), apiError(500, "internal_error"))) })
    const dialog = await open()
    await userEvent.click(within(await dialog.findByRole("alert")).getByRole("button", { name: "Tekrar dene" }))
    expect(await dialog.findByText(CAN.email)).toBeInTheDocument()
  })

  it("paylaşım kurumda kapalı: nedeni, tekrar dene yok", async () => {
    stub({ [SHARES]: apiError(403, "project_sharing_disabled") })
    const alert = await (await open()).findByRole("alert")
    expect(alert).toHaveTextContent("Kurumunda proje paylaşımı kapalı")
    expect(within(alert).queryByRole("button")).toBeNull()
  })

  it("dolu: kişiler ve departmanlar yetkileriyle; sohbetlerin paylaşılmadığı yazılı", async () => {
    stub()
    const dialog = await loaded()
    expect(dialog.getByRole("combobox", { name: "can.yildiz@ornek.com erişimi" })).toHaveValue("view")
    expect(dialog.getByRole("combobox", { name: "departman/hukuk erişimi" })).toHaveValue("edit")
    expect(dialog.getByText(/Sohbetler paylaşılmaz/)).toBeInTheDocument()
  })
})

describe("Paylaş penceresi › arama", () => {
  it("tek harfte aranmaz; yazma durunca tek istek, metin gövdede", async () => {
    const { searches } = stub()
    const dialog = await loaded()
    await userEvent.type(input(dialog), "e")
    expect(dialog.getByText("Aramak için en az 2 harf yaz.")).toBeInTheDocument()
    await userEvent.type(input(dialog), "ce")
    expect(await dialog.findByRole("option", { name: ECE.email })).toBeInTheDocument()
    expect(dialog.getByRole("option", { name: /^departman\/finans/ })).toHaveTextContent("Alt grupları da kapsar")
    expect(searches()).toEqual([{ method: "POST", path: SEARCH, body: { query: "ece" } }])
  })

  it("klavye: ok ile gezilir, Enter ekler, alan boşalır; Esc önce aramayı temizler, pencere kalır", async () => {
    stub()
    const dialog = await loaded()
    await userEvent.type(input(dialog), "ece")
    await dialog.findByRole("option", { name: ECE.email })
    await userEvent.keyboard("{ArrowDown}")
    const active = input(dialog).getAttribute("aria-activedescendant")
    expect(document.getElementById(active ?? "")).toHaveTextContent("departman/finans")
    await userEvent.keyboard("{ArrowDown}{Enter}") // başa döner
    expect(dialog.getByRole("combobox", { name: `${ECE.email} erişimi` })).toHaveValue("view")
    expect(dialog.getByText("yeni eklendi")).toBeInTheDocument()
    expect(input(dialog)).toHaveValue("")
    expect(input(dialog)).toHaveFocus()
    await userEvent.keyboard("ece{Escape}")
    expect(input(dialog)).toHaveValue("")
    await userEvent.keyboard("{Escape}")
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull())
  })

  it("listede olanlar sonuçta çıkmaz", async () => {
    stub({}, { found: { status: 200, body: { people: [{ user_id: CAN.user_id, email: CAN.email }], groups: [] } } })
    const dialog = await loaded()
    await userEvent.type(input(dialog), "can")
    expect(await dialog.findByText("Eşleşenlerin hepsi listede.")).toBeInTheDocument()
    expect(dialog.queryByRole("listbox")).toBeNull()
  })

  it("eşleşme yoksa söyler", async () => {
    stub({}, { found: { status: 200, body: { people: [], groups: [] } } })
    const dialog = await loaded()
    await userEvent.type(input(dialog), "zzz")
    expect(await dialog.findByText("“zzz” ile eşleşen kişi ya da departman yok.")).toBeInTheDocument()
  })

  it("arama sınırı dolduysa Türkçe neden, istek yinelenmez", async () => {
    const { searches } = stub({}, { found: apiError(429, "rate_limited") })
    const dialog = await loaded()
    await userEvent.type(input(dialog), "ece")
    expect(await dialog.findByRole("alert")).toBeInTheDocument()
    expect(searches()).toHaveLength(1)
  })
})

describe("Paylaş penceresi › kaydetme", () => {
  it("ekleme ve yetki değişikliği onaysız, listenin tamamı açılan sürümle gider", async () => {
    const { puts } = stub()
    const dialog = await loaded()
    expect(saveButton(dialog)).toBeDisabled()
    await add(dialog, ECE.email)
    await userEvent.selectOptions(dialog.getByRole("combobox", { name: `${CAN.email} erişimi` }), "Düzenleyebilir")
    await userEvent.click(saveButton(dialog))
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull())
    expect(puts().map((c) => c.body)).toEqual([
      {
        version: 4,
        users: [
          { user_id: CAN.user_id, level: "edit" },
          { user_id: ECE.user_id, level: "view" },
        ],
        groups: [HUKUK],
        everyone: false,
      },
    ])
  })

  it("erişim kaldırma onay ister; vazgeçince taslak durur, onaylayınca kaydedilir", async () => {
    const { puts } = stub()
    const dialog = await loaded()
    await userEvent.click(dialog.getByRole("button", { name: `${CAN.email} erişimini kaldır` }))
    expect(dialog.getByRole("heading", { name: "Kimler görüyor" })).toHaveFocus()
    await userEvent.click(saveButton(dialog))
    const confirm = within(await screen.findByRole("alertdialog", { name: `${CAN.email} erişimi kaldırılsın mı?` }))
    expect(confirm.getByText(/sohbetler silinmez, kendi geçmişlerinde kalır/)).toBeInTheDocument()
    await userEvent.click(confirm.getByRole("button", { name: "Vazgeç" }))
    expect(puts()).toEqual([])
    expect(dialog.queryByText(CAN.email)).toBeNull()
    await userEvent.click(saveButton(dialog))
    await userEvent.click(await screen.findByRole("button", { name: "Erişimi kaldır" }))
    await waitFor(() => expect(puts()).toHaveLength(1))
    expect(puts()[0].body).toMatchObject({ users: [], groups: [HUKUK] })
  })

  it("birden çok kaldırma tek onayda, adlarıyla", async () => {
    stub()
    const dialog = await loaded()
    await userEvent.click(dialog.getByRole("button", { name: `${CAN.email} erişimini kaldır` }))
    await userEvent.click(dialog.getByRole("button", { name: "departman/hukuk erişimini kaldır" }))
    await userEvent.click(saveButton(dialog))
    const confirm = within(await screen.findByRole("alertdialog", { name: "2 erişim kaldırılsın mı?" }))
    expect(confirm.getByText(`${CAN.email}, departman/hukuk`)).toBeInTheDocument()
  })

  it.each([
    {
      issue: "users.0 bulunamadı",
      details: [{ field: "users.0", issue: "not_found" }],
      text: `bulunamadı: ${CAN.email}`,
    },
    {
      issue: "sınır dolu",
      details: [{ field: "shares", issue: "too_many" }],
      text: "daha fazla kişi ya da departmanla",
    },
  ])("sunucu reddi ($issue): nedeni pencerede, taslak durur", async ({ details, text }) => {
    const error = apiError(422, "validation_error")
    stub({}, { save: () => ({ status: 422, body: { error: { ...error.body.error, details } } }) })
    const dialog = await loaded()
    await add(dialog, ECE.email)
    await userEvent.click(saveButton(dialog))
    expect(await dialog.findByRole("alert")).toHaveTextContent(text)
    expect(dialog.getByText(ECE.email)).toBeInTheDocument()
  })
})

describe("Paylaş penceresi › tüm kurum", () => {
  const org = (d: Dialog) => d.getByRole("switch", { name: "Tüm kurum" })

  it("izni olan açar; onay istenmez", async () => {
    const { puts } = stub()
    const dialog = await loaded(ORG_OPENER)
    await userEvent.click(org(dialog))
    await userEvent.click(saveButton(dialog))
    await waitFor(() => expect(puts()).toHaveLength(1))
    expect(puts()[0].body).toMatchObject({ everyone: true })
  })

  it("izni olmayan açamaz, nedeni yazılı", async () => {
    stub()
    const dialog = await loaded()
    expect(org(dialog)).toBeDisabled()
    expect(org(dialog)).toHaveAccessibleDescription(/tüm kuruma açma iznin yok/)
  })

  it("izni olmayan sahip açık projeyi kapatabilir; onayla", async () => {
    const { puts } = stub({ [SHARES]: shares({ everyone: true }) })
    const dialog = await loaded()
    await userEvent.click(org(dialog))
    expect(org(dialog)).toBeEnabled()
    await userEvent.click(saveButton(dialog))
    await screen.findByRole("alertdialog", { name: "Proje tüm kuruma kapatılsın mı?" })
    await userEvent.click(screen.getByRole("button", { name: "Kuruma kapat" }))
    await waitFor(() => expect(puts()).toHaveLength(1))
    expect(puts()[0].body).toMatchObject({ everyone: false })
  })
})

describe("Paylaş penceresi › odak", () => {
  it("açılınca arama alanında; kapanınca açan düğmede, ikinci açılışta da", async () => {
    stub()
    await loaded()
    for (const again of [false, true]) {
      if (again) await userEvent.keyboard("{Enter}")
      await waitFor(() => expect(screen.getByRole("combobox", { name: "Kişi ya da departman ekle" })).toHaveFocus())
      await userEvent.keyboard("{Escape}")
      await waitFor(() => expect(screen.getByRole("button", { name: "Paylaş" })).toHaveFocus())
    }
  })
})

describe("Paylaş penceresi › çakışma", () => {
  it("bu sırada ayrılan geri eklenmez, eklediğim durur; yeniden Kaydet güncel sürümle tek adımda", async () => {
    let changed = false
    const { puts } = stub(
      { [SHARES]: () => (changed ? shares({ version: 5, users: [] }) : shares()) },
      {
        save: () => {
          if (changed) return { status: 200, body: shares({ version: 6 }) }
          changed = true
          return apiError(409, "project_conflict")
        },
      }
    )
    const dialog = await loaded()
    await add(dialog, ECE.email)
    await userEvent.click(saveButton(dialog))
    expect(await dialog.findByRole("alert")).toHaveTextContent("Sen düzenlerken bu proje değişti")
    expect(dialog.queryByText(CAN.email)).toBeNull()
    expect(dialog.getByText(ECE.email)).toBeInTheDocument()
    await userEvent.click(dialog.getByRole("button", { name: "Güncel hâli yükle" }))
    expect(dialog.queryByText(ECE.email)).toBeNull()
    await userEvent.click(dialog.getByRole("button", { name: "Değişikliklerime dön" }))
    await userEvent.click(saveButton(dialog))
    await waitFor(() => expect(puts()).toHaveLength(2))
    expect(puts()[1].body).toMatchObject({ version: 5, users: [{ user_id: ECE.user_id, level: "view" }] })
  })

  it("çakışmadan sonra kapatılıp açılınca liste yeniden sunucudan okunur, eskisi gösterilmez", async () => {
    let waits = false
    stub({ [SHARES]: () => (waits ? PENDING : shares()) }, { save: () => apiError(409, "project_conflict") })
    const dialog = await loaded()
    await add(dialog, ECE.email)
    await userEvent.click(saveButton(dialog))
    await dialog.findByRole("alert")
    await userEvent.click(dialog.getByRole("button", { name: "Vazgeç" }))
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull())
    waits = true
    await userEvent.click(screen.getByRole("button", { name: "Paylaş" }))
    const again = within(await screen.findByRole("dialog"))
    expect(await again.findByText("Yükleniyor…")).toBeInTheDocument()
    expect(again.queryByText("Kimler görüyor")).toBeNull()
  })
})
