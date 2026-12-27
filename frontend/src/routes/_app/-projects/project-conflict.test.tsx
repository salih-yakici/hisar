/** Aynı anda düzenleme (PPY Kabul 6): sürüm gider, çakışmada yazılan durur, güncel hâl yüklenir, yeniden Kaydet tek adım. */
import { screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, describe, expect, it, vi } from "vitest"

import { apiError, renderRoute } from "@/test/app-router"
import { MEMBER, PID, project, PROMPTS, routes, stubWrites } from "./projects.fixture"

const PAGE = `/projects/${PID}`
const LIST = `${PAGE}/prompts`
const CONFLICT = /Sen düzenlerken bu proje değişti/

afterEach(() => {
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

/** İlk yazma 409; o anda sunucudaki satır `latest` olur. Sonraki yazmalar kabul edilir. */
function conflictOnce(latest: Record<string, unknown>) {
  let changed = false
  const saved = project({ ...latest, version: 6 })
  const calls = stubWrites(routes({ [PAGE]: () => (changed ? project({ version: 5, ...latest }) : project()) }), () => {
    if (changed) return { status: 200, body: saved }
    changed = true
    return apiError(409, "project_conflict")
  })
  return calls
}

const openEdit = async () => {
  await userEvent.click((await screen.findAllByRole("button", { name: "Düzenle" }))[0])
  return within(await screen.findByRole("dialog", { name: "Projeyi düzenle" }))
}

describe("Çakışma › proje formu", () => {
  it("yazılan durur, neyin değiştiği iddia edilmez, yeniden Kaydet güncel sürümle tek adımda", async () => {
    const calls = conflictOnce({ instructions: "Başkasının talimatı." })
    await renderRoute(PAGE, MEMBER)
    const form = await openEdit()
    const text = form.getByLabelText("Talimat (isteğe bağlı)")
    await userEvent.clear(text)
    await userEvent.type(text, "Benim talimatım.")
    await userEvent.click(form.getByRole("button", { name: "Kaydet" }))
    const alert = await form.findByRole("alert")
    expect(alert).toHaveTextContent(CONFLICT)
    expect(alert).not.toHaveTextContent(/talimatı|biri|başkası/i)
    expect(text).toHaveValue("Benim talimatım.")
    await userEvent.click(form.getByRole("button", { name: "Kaydet" }))
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull())
    expect(calls.map((c) => c.body)).toEqual([
      { instructions: "Benim talimatım.", version: 4 },
      { instructions: "Benim talimatım.", version: 5 },
    ])
  })

  it("dokunulmayan alan güncel değeri alır: ötekinin adı ezilmez", async () => {
    const calls = conflictOnce({ name: "Yeni ad" })
    await renderRoute(PAGE, MEMBER)
    const form = await openEdit()
    await userEvent.type(form.getByLabelText("Talimat (isteğe bağlı)"), " Ek.")
    await userEvent.click(form.getByRole("button", { name: "Kaydet" }))
    await form.findByRole("alert")
    expect(form.getByLabelText("Proje adı")).toHaveValue("Yeni ad")
    await userEvent.click(form.getByRole("button", { name: "Kaydet" }))
    await waitFor(() => expect(calls).toHaveLength(2))
    expect(calls[1].body).not.toHaveProperty("name")
  })

  it("güncel hâl yüklenir, yazılana geri dönülür", async () => {
    conflictOnce({ instructions: "Başkasının talimatı." })
    await renderRoute(PAGE, MEMBER)
    const form = await openEdit()
    const text = form.getByLabelText("Talimat (isteğe bağlı)")
    await userEvent.clear(text)
    await userEvent.type(text, "Benim talimatım.")
    await userEvent.click(form.getByRole("button", { name: "Kaydet" }))
    await userEvent.click(await form.findByRole("button", { name: "Güncel hâli yükle" }))
    expect(text).toHaveValue("Başkasının talimatı.")
    await userEvent.click(form.getByRole("button", { name: "Değişikliklerime dön" }))
    expect(text).toHaveValue("Benim talimatım.")
  })

  it("proje artık açılamıyorsa nedeni formda; yazılan durur", async () => {
    let changed = false
    stubWrites(routes({ [PAGE]: () => (changed ? apiError(404, "project_not_found") : project()) }), () => {
      changed = true
      return apiError(409, "project_conflict")
    })
    await renderRoute(PAGE, MEMBER)
    const form = await openEdit()
    await userEvent.type(form.getByLabelText("Proje adı"), " 2")
    await userEvent.click(form.getByRole("button", { name: "Kaydet" }))
    expect(await form.findByRole("alert")).toHaveTextContent("seninle paylaşılmıyor")
    expect(form.getByLabelText("Proje adı")).toHaveValue("Çeyrek satış raporu 2")
  })
})

describe("Çakışma › hazır prompt formu", () => {
  const edit = async () => {
    await userEvent.click(await screen.findByRole("button", { name: "“Bölge özeti” prompt'unu düzenle" }))
    const form = within(await screen.findByRole("dialog", { name: "Hazır prompt'u düzenle" }))
    await userEvent.type(form.getByLabelText("Ad"), " 2")
    await userEvent.click(form.getByRole("button", { name: "Kaydet" }))
    return form
  }

  it("yazılan durur, yeniden Kaydet güncel sürümle", async () => {
    let changed = false
    const latest = [{ ...PROMPTS[0], body: "Yeni metin.", version: 2 }, PROMPTS[1]]
    const calls = stubWrites(routes({ [LIST]: () => (changed ? latest : PROMPTS) }), () => {
      if (changed) return { status: 200, body: latest[0] }
      changed = true
      return apiError(409, "project_conflict")
    })
    await renderRoute(PAGE, MEMBER)
    const form = await edit()
    expect(await form.findByRole("alert")).toHaveTextContent(CONFLICT)
    expect(form.getByLabelText("Ad")).toHaveValue("Bölge özeti 2")
    expect(form.getByLabelText("Prompt metni")).toHaveValue("Yeni metin.")
    await userEvent.click(form.getByRole("button", { name: "Kaydet" }))
    await waitFor(() => expect(calls).toHaveLength(2))
    expect(calls[1].body).toEqual({ name: "Bölge özeti 2", version: 2 })
  })

  it("prompt bu sırada silindiyse nedeni formda", async () => {
    let changed = false
    stubWrites(routes({ [LIST]: () => (changed ? [PROMPTS[1]] : PROMPTS) }), () => {
      changed = true
      return apiError(409, "project_conflict")
    })
    await renderRoute(PAGE, MEMBER)
    const form = await edit()
    expect(await form.findByRole("alert")).toHaveTextContent("Bu hazır prompt bulunamadı")
  })
})
