/** Genel sohbetin görüşme sesi (GSS Kabul 2–3): anahtar açıkken seçici, kapalıyken gizli ve seçim saklanır; "default"
 * listede yok, Duru her zaman; uyarı sunucudan (`voice_available`); ses modelleri kapalı notu; salt okunur; liste
 * okunamazsa bilgi satırı ve tekrar dene (öteki alanlar kaydedilir); 422 alanın altında. Gerçek rota ağacıyla. */
import { screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, describe, expect, it, vi } from "vitest"

import { PENDING, apiError, me, renderRoute, stubApi, type Routes } from "@/test/app-router"

const PAGE = "/settings?section=assistants"
const SETTINGS = "/tenants/me/general-assistant"
const VOICES = "/voice/voices"
const LIBRARY = "/voice/library"
const MANAGER = me(["studio.assistants.manage", "voice.use"])
const VIEWER = me(["studio.assistants.publish", "studio.assistants.view", "voice.use"])

const BASE = {
  enabled: true,
  instructions: "",
  changed_by: null,
  changed_at: null,
  documents: false,
  voice_call: true,
  voice: null,
  voice_available: true,
}
const ANONS = "b7c1e0aa-0000-4000-8000-000000000001"
const voice = (id: string, name: string, kind: "preset" | "clone" = "preset") => ({
  id,
  name,
  description: `${name} açıklaması`,
  kind,
  language: "tr",
  tags: [],
})
const LIST = [
  voice("default", "Varsayılan"),
  voice("duru", "Duru"),
  voice("ebru", "Ebru"),
  voice(ANONS, "Kurumsal Anons", "clone"),
  // Grup üyesine /voice/voices gruplu sesi de verir: seçicide görünmemeli (kütüphanede kısıtlı)
  voice("b7c1e0aa-0000-4000-8000-000000000002", "Satış Ekibi", "clone"),
]
// Kütüphane kaydı (kurum sesleri buradan; durum ve grup kısıtı yalnızca burada)
const profile = (id: string, name: string, status = "approved", allowed_groups: string[] = []) => ({
  id,
  name,
  description: `${name} açıklaması`,
  kind: "designed",
  status,
  allowed_groups,
})
const PROFILES = [
  profile(ANONS, "Kurumsal Anons"),
  profile("b7c1e0aa-0000-4000-8000-000000000002", "Satış Ekibi", "approved", ["satis"]),
  profile("b7c1e0aa-0000-4000-8000-000000000003", "Taslak Ses", "approval_pending"),
]

const full = (over: Routes = {}): Routes => ({
  [SETTINGS]: BASE,
  "/tenants/me/general-assistant/collections": { collection_ids: [] },
  "/collections": [],
  [VOICES]: LIST,
  [LIBRARY]: PROFILES,
  ...over,
})
const panel = async () => within(await screen.findByRole("form", { name: /Genel asistan/ }))
const picker = async () => within(await screen.findByRole("radiogroup", { name: "Görüşme sesi" }))
const putBody = (fetch: ReturnType<typeof stubApi>) => {
  const call = fetch.mock.calls.find(
    ([url, init]: unknown[]) => String(url).endsWith(SETTINGS) && (init as RequestInit | undefined)?.method === "PUT"
  ) as [string, RequestInit] | undefined
  return call ? (JSON.parse(String(call[1].body)) as Record<string, unknown>) : undefined
}
// Sunucunun ayırt etmeyen ses reddi (GSS Kabul 3)
const REJECTED = {
  status: 422,
  body: {
    error: {
      code: "validation_error",
      message: "x",
      request_id: "r",
      details: [{ field: "voice", issue: "unsupported" }],
    },
  },
}
const WARNING = "Seçili ses kullanılamıyor; görüşmede Duru kullanılıyor."
const ENGINES_OFF = /Ses modelleri bu kurulumda kapalı/

afterEach(() => vi.unstubAllGlobals())

describe("Genel sohbet › görüşme sesi", () => {
  it("yükleniyor: liste gelene kadar iskelet", async () => {
    stubApi(full({ [VOICES]: PENDING }))
    await renderRoute(PAGE, MANAGER)
    const form = await panel()
    expect(form.getByText("Görüşme sesi")).toBeInTheDocument()
    expect(form.queryByRole("radiogroup")).toBeNull()
    expect(form.getAllByRole("status").length).toBeGreaterThan(0)
  })

  it("dolu: seçilmemişse Duru seçili, Varsayılan yok; hazır ve kurum sesleri ayrı grup", async () => {
    stubApi(full())
    await renderRoute(PAGE, MANAGER)
    const group = await picker()
    expect(group.getByRole("radio", { name: /Duru/ })).toBeChecked()
    expect(group.queryByRole("radio", { name: /Varsayılan/ })).toBeNull()
    expect(group.getByRole("group", { name: "Hazır sesler" })).toBeInTheDocument()
    const clones = group.getByRole("group", { name: "Kurum sesleri" })
    expect(within(clones).getByRole("radio", { name: /Kurumsal Anons/ })).toBeInTheDocument()
    expect(screen.queryByText(WARNING)).toBeNull()
    expect(screen.queryByText(ENGINES_OFF)).toBeNull()
  })

  it("kurum sesleri kütüphaneden: gruba kısıtlı ve onaysız ses listede yok", async () => {
    stubApi(full())
    await renderRoute(PAGE, MANAGER)
    const clones = (await picker()).getByRole("group", { name: "Kurum sesleri" })
    expect(
      within(clones)
        .getAllByRole("radio")
        .map((r) => r.getAttribute("value"))
    ).toEqual([ANONS])
    expect(screen.queryByRole("radio", { name: /Satış Ekibi/ })).toBeNull()
    expect(screen.queryByRole("radio", { name: /Taslak Ses/ })).toBeNull()
  })

  it("kütüphane okunamazsa: hazır sesler çalışır, kurum sesi yok, not görünür", async () => {
    stubApi(full({ [LIBRARY]: apiError(500, "internal") }))
    await renderRoute(PAGE, MANAGER)
    const group = await picker()
    expect(group.getByRole("radio", { name: /Duru/ })).toBeChecked()
    expect(group.queryByRole("group", { name: "Kurum sesleri" })).toBeNull()
    expect(
      screen.getByText("Kurum sesleri alınamadı; şimdilik yalnızca hazır sesler listeleniyor.")
    ).toBeInTheDocument()
  })

  it("anahtar kapalıyken gizli; seçim saklanır ve kaydedilir", async () => {
    const fetch = stubApi(full())
    await renderRoute(PAGE, MANAGER)
    const form = await panel()
    await userEvent.click((await picker()).getByRole("radio", { name: /Ebru/ }))
    await userEvent.click(form.getByRole("switch", { name: "Sesli görüşme" }))
    expect(form.queryByRole("radiogroup")).toBeNull()
    await userEvent.click(form.getByRole("switch", { name: "Sesli görüşme" }))
    expect((await picker()).getByRole("radio", { name: /Ebru/ })).toBeChecked()
    await userEvent.click(form.getByRole("switch", { name: "Sesli görüşme" }))
    await userEvent.click(form.getByRole("button", { name: "Kaydet" }))
    await waitFor(() => expect(putBody(fetch)).toMatchObject({ voice_call: false, voice: "ebru" }))
  })

  it("seçilmemiş ses değişmeden kaydedilince anahtar gitmez (kayıtlı değer değişmez)", async () => {
    const fetch = stubApi(full())
    await renderRoute(PAGE, MANAGER)
    const form = await panel()
    await picker()
    await userEvent.click(form.getByRole("switch", { name: "Kişisel bellek" }))
    await userEvent.click(form.getByRole("button", { name: "Kaydet" }))
    await waitFor(() => expect(putBody(fetch)).toBeDefined())
    expect(putBody(fetch)).not.toHaveProperty("voice")
  })

  it("kullanılamayan seçili ses: uyarı sunucudan; başka ses seçilince kalkar", async () => {
    const gone = "b7c1e0aa-0000-4000-8000-000000000009"
    stubApi(full({ [SETTINGS]: { ...BASE, voice: gone, voice_available: false } }))
    await renderRoute(PAGE, MANAGER)
    const group = await picker()
    expect(screen.getByText(WARNING)).toBeInTheDocument()
    expect(group.queryByRole("radio", { checked: true })).toBeNull()
    await userEvent.click(group.getByRole("radio", { name: /Duru/ }))
    expect(screen.queryByText(WARNING)).toBeNull()
  })

  it("ses modelleri kapalı: not ve tek seçenek Duru", async () => {
    stubApi(full({ [SETTINGS]: { ...BASE, voice_available: null }, [VOICES]: [voice("default", "Varsayılan")] }))
    await renderRoute(PAGE, MANAGER)
    const group = await picker()
    expect(screen.getByText(ENGINES_OFF)).toBeInTheDocument()
    expect(group.getAllByRole("radio").map((r) => r.getAttribute("value"))).toEqual(["duru"])
    expect(group.getByRole("radio", { name: /Duru/ })).toBeChecked()
  })

  it("salt okunur: seçili ses görünür, değiştirilemez", async () => {
    stubApi(full({ [SETTINGS]: { ...BASE, voice: "ebru" } }))
    await renderRoute(PAGE, VIEWER)
    const group = await picker()
    expect(group.getByRole("radio", { name: /Ebru/ })).toBeChecked()
    for (const radio of group.getAllByRole("radio")) expect(radio).toBeDisabled()
  })

  it("liste okunamazsa (403): bilgi satırı ve tekrar dene; öteki alanlar kaydedilir, ses gitmez", async () => {
    const fetch = stubApi(full({ [SETTINGS]: { ...BASE, voice: "ebru" }, [VOICES]: apiError(403, "forbidden") }))
    await renderRoute(PAGE, MANAGER)
    const form = await panel()
    expect(await form.findByText(/Ses listesi alınamadı: Bu işlem için yetkin yok/)).toBeInTheDocument()
    expect(form.getByRole("button", { name: "Tekrar dene" })).toBeInTheDocument()
    expect(form.queryByRole("radiogroup")).toBeNull()
    await userEvent.click(form.getByRole("switch", { name: "Kişisel bellek" }))
    await userEvent.click(form.getByRole("button", { name: "Kaydet" }))
    await waitFor(() => expect(putBody(fetch)).toMatchObject({ user_memory: false }))
    expect(putBody(fetch)).not.toHaveProperty("voice")
  })

  it("sesli görüşme kapalı, kayıtlı ses artık uygunsuz: talimat kaydında ses gitmez, kayıt başarılı", async () => {
    const gone = "b7c1e0aa-0000-4000-8000-000000000009"
    const saved = { ...BASE, voice_call: false, voice: gone, voice_available: false }
    const fetch = stubApi(full({ [SETTINGS]: saved }))
    await renderRoute(PAGE, MANAGER)
    const form = await panel()
    await userEvent.type(form.getByRole("textbox", { name: /Genel asistana talimat/ }), "Resmi yaz.")
    await userEvent.click(form.getByRole("button", { name: "Kaydet" }))
    expect(await screen.findAllByText("Genel asistan ayarı kaydedildi.")).not.toHaveLength(0)
    expect(putBody(fetch)).toMatchObject({ instructions: "Resmi yaz.", voice_call: false })
    expect(putBody(fetch)).not.toHaveProperty("voice")
  })

  it("görünmeyen seçicide ses reddi (422): hata formun altında görünür", async () => {
    let calls = 0
    stubApi(full({ [SETTINGS]: () => (calls++ === 0 ? BASE : REJECTED) }))
    await renderRoute(PAGE, MANAGER)
    const form = await panel()
    await userEvent.click((await picker()).getByRole("radio", { name: /Kurumsal Anons/ }))
    await userEvent.click(form.getByRole("switch", { name: "Sesli görüşme" }))
    expect(form.queryByRole("radiogroup")).toBeNull()
    await userEvent.click(form.getByRole("button", { name: "Kaydet" }))
    expect(
      await form.findByText("Seçilen görüşme sesi genel sohbette kullanılamaz. Sesli görüşmeyi açıp başka bir ses seç.")
    ).toBeInTheDocument()
  })

  it("sunucu sesi reddederse (422) hata seçicinin altında, nedeni söylenmez", async () => {
    let calls = 0
    stubApi(full({ [SETTINGS]: () => (calls++ === 0 ? BASE : REJECTED) }))
    await renderRoute(PAGE, MANAGER)
    const form = await panel()
    await userEvent.click((await picker()).getByRole("radio", { name: /Kurumsal Anons/ }))
    await userEvent.click(form.getByRole("button", { name: "Kaydet" }))
    expect(await form.findByText("Bu ses genel sohbette kullanılamaz. Listeden başka bir ses seç.")).toBeInTheDocument()
  })
})
