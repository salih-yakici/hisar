/** Yetkiye göre proje sayfası (PPY Kabul 3, 4): görünen düğmeler, kimler görüyor, gizlilik cümlesi, ayrılma ve silme. */
import { screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, describe, expect, it, vi } from "vitest"

import { apiError, content, renderRoute, stubApi } from "@/test/app-router"
import { limits, MEMBER, PID, project, PROMPTS, routes, stubWrites, TENANT } from "./projects.fixture"

const PAGE = `/projects/${PID}`
const SHARING = { users: 2, groups: 1, everyone: false }
const other = (access: string, over: Record<string, unknown> = {}) =>
  project({ access, owner_email: "can.yildiz@ornek.com", sharing: SHARING, can_leave: true, ...over })
const open = async (p: unknown, over = {}) => {
  stubApi(routes({ [PAGE]: p, ...over }))
  await renderRoute(PAGE, MEMBER)
  await screen.findByRole("heading", { name: "Çeyrek satış raporu" })
  await screen.findByRole("heading", { name: "Hazır prompt'lar" })
}
const button = (name: string) => screen.queryAllByRole("button", { name }).length

afterEach(() => {
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

describe("Proje sayfası › yetkiye göre", () => {
  it.each([
    { access: "owner", edit: 2, remove: 1, leave: 0, prompt: 1 },
    { access: "edit", edit: 2, remove: 0, leave: 1, prompt: 1 },
    { access: "view", edit: 0, remove: 0, leave: 1, prompt: 0 },
  ])("$access: görünen düğmeler", async ({ access, edit, remove, leave, prompt }) => {
    await open(access === "owner" ? project({ sharing: SHARING }) : other(access))
    expect(button("Düzenle")).toBe(edit) // başlıkta ve talimat kartında
    expect(button("Sil")).toBe(remove)
    expect(button("Projeden ayrıl")).toBe(leave)
    expect(button("Prompt ekle")).toBe(prompt)
    expect(await screen.findByRole("button", { name: /^Bölge özeti/ })).toBeEnabled()
    expect(button("“Bölge özeti” prompt'unu düzenle")).toBe(prompt)
    expect(button("“Bölge özeti” prompt'unu sil")).toBe(prompt)
  })

  it("kurumda paylaşım kapalı (kısıt 0): Paylaş yok, kimler görüyor düz yazı", async () => {
    await open(project(), { "/tenants/me": { ...TENANT, limits: limits({ project_shares_max: 0 }) } })
    expect(button("Paylaş")).toBe(0)
    expect(screen.getByText("Yalnızca sen görürsün")).toBeInTheDocument()
    expect(button("Yalnızca sen görürsün")).toBe(0)
    expect(button("Sil")).toBe(1)
  })

  it("yalnızca departmanla ya da kurumla gelen ayrılamaz", async () => {
    await open(other("view", { can_leave: false }))
    expect(button("Projeden ayrıl")).toBe(0)
  })

  it("başkasının projesi: yetki, sahibi ve sayılar; sohbetlerini sahibin görmediği yazılı", async () => {
    await open(other("view"))
    const page = await content()
    expect(page.getByText("Görüntüleyebilir")).toBeInTheDocument()
    expect(page.getByText("Sahibi: can.yildiz@ornek.com")).toBeInTheDocument()
    expect(page.getByText("2 kişi ve 1 departman görüyor")).toBeInTheDocument()
    expect(page.getByText("Proje sahibi ve paylaşılan kişiler sohbetlerini görmez.")).toBeInTheDocument()
    expect(page.queryByText(/kimse göremez/)).toBeNull()
  })

  it.each([
    [SHARING, "Sen, 2 kişi ve 1 departman görüyor"],
    [{ users: 1, groups: 0, everyone: false }, "Sen ve 1 kişi görüyor"],
    [{ users: 0, groups: 0, everyone: true }, "Kurumdaki herkes görüyor"],
  ])("kendi projen: kimler görüyor (%o)", async (sharing, text) => {
    await open(project({ sharing }))
    expect(screen.getByText(text)).toBeInTheDocument()
  })

  it("görüntüleyen boş projede eklemeye yönlendirilmez, kimin ekleyeceği yazılı", async () => {
    await open(other("view", { instructions: "" }), { [`${PAGE}/prompts`]: [], "/conversations": [] })
    expect(await screen.findByText(/hazır prompt yok\. Eklemeyi projeyi düzenleyebilenler yapar/)).toBeInTheDocument()
    expect(screen.getByText(/talimat yok\. Eklemeyi projeyi düzenleyebilenler yapar/)).toBeInTheDocument()
    expect(button("Talimat ekle")).toBe(0)
  })
})

describe("Proje sayfası › ayrılma ve silme", () => {
  const ask = async (name: string) => {
    await userEvent.click(await screen.findByRole("button", { name }))
    return within(await screen.findByRole("alertdialog"))
  }

  it("ayrılınca Benimle paylaşılanlar açılır; geri tuşu projeye dönmez", async () => {
    const calls = stubWrites(routes({ [PAGE]: other("edit") }), () => ({ status: 204 }))
    const { router } = await renderRoute(PAGE, MEMBER)
    const length = router.history.length
    const dialog = await ask("Projeden ayrıl")
    expect(dialog.getByText(/açtığın sohbetler silinmez, geçmişinde kalır/)).toBeInTheDocument()
    await userEvent.click(dialog.getByRole("button", { name: "Projeden ayrıl" }))
    await waitFor(() => expect(router.state.location.pathname).toBe("/projects"))
    expect(router.state.location.search).toEqual({ tab: "shared" })
    expect(router.history.length).toBe(length)
    expect(calls).toEqual([{ method: "DELETE", path: `${PAGE}/shares/me`, body: undefined }])
  })

  it("ayrılamazsa nedeni pencerede", async () => {
    stubWrites(routes({ [PAGE]: other("edit") }), () => apiError(403, "forbidden"))
    await renderRoute(PAGE, MEMBER)
    const dialog = await ask("Projeden ayrıl")
    await userEvent.click(dialog.getByRole("button", { name: "Projeden ayrıl" }))
    expect(await dialog.findByRole("alert")).toHaveTextContent("yetkin yok")
  })

  it("paylaşılan projeyi silerken ötekilerin sohbetlerinin kaldığı yazılı; onların sayısı yok", async () => {
    const calls = stubWrites(routes({ [PAGE]: project({ sharing: SHARING, conversation_count: 0 }) }), () => ({
      status: 204,
    }))
    const { router } = await renderRoute(PAGE, MEMBER)
    const dialog = await ask("Sil")
    expect(dialog.getByText(/Kendi sohbetleri silinmez, geçmişlerinde kalır/)).toBeInTheDocument()
    expect(dialog.getByText(new RegExp(`${PROMPTS.length} hazır prompt kalıcı olarak silinir`))).toBeInTheDocument()
    await userEvent.click(dialog.getByRole("button", { name: "Projeyi sil" }))
    await waitFor(() => expect(router.state.location.pathname).toBe("/projects"))
    expect(calls.map((c) => c.method)).toEqual(["DELETE"])
  })
})
