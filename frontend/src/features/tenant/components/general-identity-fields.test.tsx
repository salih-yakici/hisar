/** Genel asistanın adı ve simgesi (IKK): Ayarlar › Asistanlar'daki kart gerçek rota ağacıyla çizilir. */
import { screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, describe, expect, it, vi } from "vitest"

import { me, renderRoute, stubApi } from "@/test/app-router"

const PAGE = "/settings?section=assistants"
const SETTINGS = "/tenants/me/general-assistant"
const MANAGER = me(["studio.assistants.manage"])
const SAVED = { enabled: true, instructions: "", name: null, avatar: null, changed_at: null }

const open = (saved: object) => stubApi({ [SETTINGS]: saved, [`${SETTINGS}/collections`]: { collection_ids: [] } })
const panel = async () => within(await screen.findByRole("form", { name: /Genel asistan/ }))
const saved = (fetch: ReturnType<typeof stubApi>) => {
  const init = fetch.mock.calls.map((c: unknown[]) => c[1] as RequestInit | undefined).find((i) => i?.method === "PUT")
  return init ? (JSON.parse(String(init.body)) as unknown) : undefined
}

afterEach(() => vi.unstubAllGlobals())

describe("Genel asistanın adı ve simgesi", () => {
  it("ad ve simge: yalnız değişen gider, talimat aynı kalır (K3); not eski adı hatırlatır", async () => {
    const current = { ...SAVED, name: "Ada", avatar: null, instructions: "Sen Ada'sın." }
    const fetch = open(current)
    await renderRoute(PAGE, MANAGER)
    const form = await panel()
    const name = form.getByRole("textbox", { name: "Adı" })
    expect(name).toHaveValue("Ada")
    expect(form.queryByText(/Asistan adını talimattan öğrenir/)).toBeNull()
    await userEvent.clear(name)
    await userEvent.type(name, "Eda")
    expect(form.getByRole("textbox", { name: "Talimat" })).toHaveAccessibleDescription(/Talimatta eski adı geçiyorsa/)
    await userEvent.click(form.getByRole("button", { name: "Kaydet" }))
    await waitFor(() => expect(saved(fetch)).toMatchObject({ name: "Eda", instructions: "Sen Ada'sın." }))
    expect(saved(fetch)).not.toHaveProperty("avatar")
  })

  it("boş ad varsayılana döner; simge diyalogdan seçilir, Vazgeç değiştirmez", async () => {
    const fetch = open({ ...SAVED, name: "Ada", avatar: "preset:orbit-teal" })
    await renderRoute(PAGE, MANAGER)
    const form = await panel()
    const pick = async (button: string) => {
      await userEvent.click(form.getByRole("button", { name: "Simgeyi değiştir" }))
      const dialog = within(await screen.findByRole("dialog", { name: "Simge seç" }))
      expect(dialog.getByRole("radio", { checked: true })).toHaveAccessibleName("Simge 26")
      await userEvent.click(dialog.getByRole("radio", { name: "Simge 1" }))
      await userEvent.click(dialog.getByRole("button", { name: button }))
    }
    await pick("Vazgeç")
    expect(form.queryByRole("button", { name: "Kaydet" })).toBeNull()
    await pick("Seç")
    await userEvent.clear(form.getByRole("textbox", { name: "Adı" }))
    await userEvent.click(form.getByRole("button", { name: "Kaydet" }))
    await waitFor(() => expect(saved(fetch)).toMatchObject({ name: null, avatar: "preset:bot-navy" }))
  })
})
