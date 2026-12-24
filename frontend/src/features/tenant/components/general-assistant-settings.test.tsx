/** Genel asistan ayarı (ADR-037, GY adım 7): yetenek anahtarları, koleksiyon bağı (yalnızca izinle), web notu ve
 * içerik uyarısı (security koşul 5); grafik ve sunum satırları, kurum sunumu kapalıyken not (GY 9c). Ayarlar ›
 * Asistanlar bölümü gerçek rota ağacıyla çizilir. */
import { screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, describe, expect, it, vi } from "vitest"

import { PENDING, apiError, me, renderRoute, stubApi, type Routes } from "@/test/app-router"

const PAGE = "/settings?section=assistants"
const SETTINGS = "/tenants/me/general-assistant"
const LINKS = "/tenants/me/general-assistant/collections"
const FEATURES = {
  browser: false,
  chat_streaming: true,
  code_exec: true,
  semantic_guard: false,
  web_search: true,
  presentations: true,
}
const MANAGER = me(["studio.assistants.manage"], { features: FEATURES })
// Sunum anahtarını da değiştirebilen (Ayarlar bağlantısını görür)
const ADMIN = me(["studio.assistants.manage", "docgen.templates.manage"], { features: FEATURES })
// Yayın izni olan ama asistan yönetemeyen: bölümü görür, ayarı değiştiremez
const VIEWER = me(["studio.assistants.publish", "studio.assistants.view"])

const BASE = {
  enabled: true,
  instructions: "",
  changed_by: null,
  changed_at: null,
  code_exec: true,
  file_upload: true,
  documents: true,
  user_memory: true,
  web_search: false,
  plan_mode_allowed: true,
  charts: true,
  presentations: true,
}
// Ayar PUT gövdesi (değişiklik yokken): yanıttaki iz alanları gövdeye girmez
const BASE_BODY = {
  enabled: true,
  instructions: "",
  code_exec: true,
  file_upload: true,
  documents: true,
  user_memory: true,
  web_search: false,
  charts: true,
  presentations: true,
  voice_call: false,
}
const collection = (id: string, name: string, groups: string[] = []) => ({
  id,
  name,
  description: null,
  access: "edit",
  allowed_groups: groups,
  api_access: false,
  created_at: "2026-12-01T10:00:00Z",
  document_count: 4,
  ready_count: 4,
  failed_count: 0,
  total_bytes: 1000,
})
const COLLECTIONS = [collection("c1", "İK politikaları", ["ik"]), collection("c2", "Satış el kitabı")]

const full = (over: Routes = {}): Routes => ({
  [SETTINGS]: BASE,
  [LINKS]: { collection_ids: ["c1"] },
  "/collections": COLLECTIONS,
  ...over,
})

const panel = async () => within(await screen.findByRole("form", { name: /Genel asistan/ }))
const bodyOf = (fetch: ReturnType<typeof stubApi>, path: string) => {
  const call = fetch.mock.calls.find(
    ([url, init]: unknown[]) => String(url).endsWith(path) && (init as RequestInit | undefined)?.method === "PUT"
  ) as [string, RequestInit] | undefined
  return call ? (JSON.parse(String(call[1].body)) as unknown) : undefined
}

afterEach(() => vi.unstubAllGlobals())

describe("Genel asistan ayarı", () => {
  it("yükleniyor: ayar ve bağ gelene kadar iskelet", async () => {
    stubApi({ [SETTINGS]: PENDING, [LINKS]: PENDING })
    await renderRoute(PAGE, MANAGER)
    await screen.findByRole("heading", { level: 1, name: "Ayarlar" })
    const anchor = await waitFor(() => {
      const el = document.getElementById("general-assistant")
      if (!el) throw new Error("bölüm yok")
      return el
    })
    expect(within(anchor).getByRole("status")).toBeInTheDocument()
    expect(screen.queryByRole("form", { name: /Genel asistan/ })).toBeNull()
  })

  it("hata: Türkçe mesaj ve tekrar dene", async () => {
    stubApi({ [SETTINGS]: apiError(500, "internal"), [LINKS]: { collection_ids: [] } })
    await renderRoute(PAGE, MANAGER)
    const alert = await screen.findByRole("alert")
    expect(within(alert).getByRole("button", { name: "Tekrar dene" })).toBeInTheDocument()
  })

  it("boş: bağlı koleksiyon yoksa seçmeye yönlendirir", async () => {
    stubApi(full({ [LINKS]: { collection_ids: [] } }))
    await renderRoute(PAGE, MANAGER)
    const form = await panel()
    expect(
      await form.findByText("Henüz koleksiyon seçilmedi. Seçene kadar genel asistan belge aramaz.")
    ).toBeInTheDocument()
  })

  it("dolu: anahtarlar ve bağlı koleksiyon; kaydedince iki PUT", async () => {
    const fetch = stubApi(full())
    await renderRoute(PAGE, MANAGER)
    const form = await panel()
    expect(form.getByRole("switch", { name: "Kod çalıştırma" })).toBeChecked()
    expect(form.getByRole("switch", { name: "İnternette arama" })).not.toBeChecked()
    expect(await form.findByRole("checkbox", { name: /İK politikaları/ })).toBeChecked()

    await userEvent.click(form.getByRole("switch", { name: "Dosya ekleme" }))
    await userEvent.click(form.getByRole("checkbox", { name: /Satış el kitabı/ }))
    await userEvent.click(form.getByRole("button", { name: "Kaydet" }))

    await waitFor(() => expect(bodyOf(fetch, SETTINGS)).toBeDefined())
    expect(bodyOf(fetch, LINKS)).toEqual({ collection_ids: ["c1", "c2"] })
    expect(bodyOf(fetch, SETTINGS)).toEqual({
      enabled: true,
      instructions: "",
      code_exec: true,
      file_upload: false,
      documents: true,
      user_memory: true,
      web_search: false,
      plan_mode_allowed: true,
      charts: true,
      presentations: true,
      voice_call: false,
    })
  })

  it("koleksiyon arşivdeyse hata alanın altında, ayar gönderilmez", async () => {
    // İlk istek okuma (GET), sonraki yazma (PUT) → 409
    let calls = 0
    const fetch = stubApi(
      full({ [LINKS]: () => (calls++ === 0 ? { collection_ids: ["c1"] } : apiError(409, "collection_archived")) })
    )
    await renderRoute(PAGE, MANAGER)
    const form = await panel()
    await userEvent.click(await form.findByRole("checkbox", { name: /Satış el kitabı/ }))
    await userEvent.click(form.getByRole("button", { name: "Kaydet" }))
    expect(await form.findByText(/Koleksiyon arşivde/)).toBeInTheDocument()
    expect(bodyOf(fetch, SETTINGS)).toBeUndefined()
  })

  it("yalnızca anahtar değişince koleksiyon PUT'u yok", async () => {
    const fetch = stubApi(full())
    await renderRoute(PAGE, MANAGER)
    const form = await panel()
    await form.findByRole("checkbox", { name: /İK politikaları/ })
    await userEvent.click(form.getByRole("switch", { name: "Kişisel bellek" }))
    await userEvent.click(form.getByRole("button", { name: "Kaydet" }))
    await waitFor(() => expect(bodyOf(fetch, SETTINGS)).toMatchObject({ user_memory: false }))
    expect(bodyOf(fetch, LINKS)).toBeUndefined()
  })

  it("izinsiz: anahtarları görür, değiştiremez; koleksiyonları görmez, istemez", async () => {
    const fetch = stubApi(full())
    await renderRoute(PAGE, VIEWER)
    const form = await panel()
    expect(form.getByRole("switch", { name: "Kod çalıştırma" })).toBeDisabled()
    expect(form.getByRole("switch", { name: "Planlama" })).toBeDisabled()
    expect(form.getByRole("switch", { name: "Planlama" })).toBeChecked()
    expect(form.getByRole("switch", { name: "Genel asistan" })).toBeDisabled()
    expect(form.getByText("Bu ayarları yalnızca asistan yönetme izni olanlar değiştirebilir.")).toBeInTheDocument()
    expect(form.queryByRole("heading", { name: "Genel sohbetin arayacağı koleksiyonlar" })).toBeNull()
    expect(form.queryByRole("button", { name: "Kaydet" })).toBeNull()
    expect(fetch.mock.calls.some(([url]: unknown[]) => String(url).endsWith(LINKS))).toBe(false)
  })

  it("web açılınca yurt dışı notu; belge ya da dosya da açıksa içerik uyarısı; kurumda kapalıysa not", async () => {
    stubApi(full({ "/tenants/me/web-search": { allowed: false, editable: false, monthly_limit: 0, set_by: null } }))
    await renderRoute(PAGE, MANAGER)
    const form = await panel()
    const warning = /belge ve dosya içeriğinden parçalar internet arama sorgusuna girebilir/
    expect(form.queryByText(warning)).toBeNull()

    await userEvent.click(form.getByRole("switch", { name: "İnternette arama" }))
    expect(form.getByText(/yurt dışındaki arama hizmetine/)).toBeInTheDocument()
    expect(form.getByText(warning)).toBeInTheDocument()
    expect(
      await form.findByText(/Kurumunda internette arama kapalı; açılana kadar genel asistan aramaz/)
    ).toBeInTheDocument()

    // Belge ve dosya kapanınca uyarı kalkar, yurt dışı notu kalır
    await userEvent.click(form.getByRole("switch", { name: "Belge araması" }))
    await userEvent.click(form.getByRole("switch", { name: "Dosya ekleme" }))
    expect(form.queryByText(warning)).toBeNull()
    expect(form.getByText(/yurt dışındaki arama hizmetine/)).toBeInTheDocument()
  })

  it("yanıtta anahtar yoksa varsayılan: web kapalı, öbürleri açık", async () => {
    stubApi(full({ [SETTINGS]: { enabled: true, instructions: "", changed_by: null, changed_at: null } }))
    await renderRoute(PAGE, MANAGER)
    const form = await panel()
    expect(form.getByRole("switch", { name: "Belge araması" })).toBeChecked()
    expect(form.getByRole("switch", { name: "İnternette arama" })).not.toBeChecked()
    expect(form.getByRole("switch", { name: "Planlama" })).toBeChecked()
    expect(form.getByRole("switch", { name: "Grafik" })).toBeChecked()
    expect(form.getByRole("switch", { name: "Sunum" })).toBeChecked()
  })

  it("grafik ve sunum kapatılınca gövdede false; koleksiyon PUT'u yok", async () => {
    const fetch = stubApi(full())
    await renderRoute(PAGE, MANAGER)
    const form = await panel()
    await form.findByRole("checkbox", { name: /İK politikaları/ })
    await userEvent.click(form.getByRole("switch", { name: "Grafik" }))
    await userEvent.click(form.getByRole("switch", { name: "Sunum" }))
    await userEvent.click(form.getByRole("button", { name: "Kaydet" }))
    await waitFor(() => expect(bodyOf(fetch, SETTINGS)).toBeDefined())
    expect(bodyOf(fetch, SETTINGS)).toEqual({
      ...BASE_BODY,
      plan_mode_allowed: true,
      charts: false,
      presentations: false,
    })
    expect(bodyOf(fetch, LINKS)).toBeUndefined()
  })

  it("sesli görüşme (GSA K2): kapalı başlar, yardım metni yeteneklerin olmadığını söyler; açınca gövdede true", async () => {
    const fetch = stubApi(full())
    await renderRoute(PAGE, MANAGER)
    const form = await panel()
    await form.findByRole("checkbox", { name: /İK politikaları/ })
    const voice = form.getByRole("switch", { name: "Sesli görüşme" })
    expect(voice).not.toBeChecked()
    expect(voice).toHaveAccessibleDescription(/belge araması ve öteki yetenek anahtarları olmadan çalışır/)
    await userEvent.click(voice)
    await userEvent.click(form.getByRole("button", { name: "Kaydet" }))
    await waitFor(() => expect(bodyOf(fetch, SETTINGS)).toBeDefined())
    expect(bodyOf(fetch, SETTINGS)).toEqual({ ...BASE_BODY, plan_mode_allowed: true, voice_call: true })
  })

  it("sunum: kurumda kapalıysa izinliye not ve Ayarlar bağlantısı", async () => {
    stubApi(full({ "/tenants/me": { limits: { presentations_allowed: 0 } } }))
    await renderRoute(PAGE, ADMIN)
    const form = await panel()
    expect(
      await form.findByText(/Kurumunda sunum hazırlama kapalı; açılana kadar genel asistan sunum hazırlamaz/)
    ).toBeInTheDocument()
    expect(form.getByRole("link", { name: "Ayarlar › Sunum şablonları" })).toHaveAttribute(
      "href",
      "/settings?section=org#presentation-templates"
    )
  })

  it("sunum: kurumda kapalıysa izinsize 'kurum yöneticisi açınca', bağlantı yok", async () => {
    stubApi(full({ "/tenants/me": { limits: { presentations_allowed: 0 } } }))
    await renderRoute(PAGE, MANAGER)
    const form = await panel()
    expect(
      await form.findByText("Kurumunda sunum hazırlama kapalı; kurum yöneticisi açınca genel asistan sunum hazırlar.")
    ).toBeInTheDocument()
    expect(form.queryByRole("link", { name: "Ayarlar › Sunum şablonları" })).toBeNull()
  })

  it("sunum: kurulumda kapalıysa kurulum notu; kurumda açıksa not yok", async () => {
    stubApi(full({ "/tenants/me": { limits: { presentations_allowed: 1 } } }))
    await renderRoute(PAGE, me(["studio.assistants.manage"], { features: { ...FEATURES, presentations: false } }))
    const form = await panel()
    expect(form.getByText(/Sunum hazırlama bu kurulumda henüz kapalı/)).toBeInTheDocument()
    expect(form.queryByText(/Kurumunda sunum hazırlama kapalı/)).toBeNull()
  })

  it("sunum kapalı, kod çalıştırma açık: kodla .pptx notu; kod da kapanınca not kalkar", async () => {
    stubApi(full({ [SETTINGS]: { ...BASE, presentations: false } }))
    await renderRoute(PAGE, MANAGER)
    const form = await panel()
    const note = /genel asistan kodla dosya \(.pptx dahil\) üretebilir; onu Kod çalıştırma anahtarı kapatır/
    expect(form.getByText(note)).toBeInTheDocument()
    await userEvent.click(form.getByRole("switch", { name: "Kod çalıştırma" }))
    expect(form.queryByText(note)).toBeNull()
  })

  it("planlama: kurum kapattıysa kapalı görünür; açıp kaydedince gövdede alan, koleksiyon PUT'u yok", async () => {
    const fetch = stubApi(full({ [SETTINGS]: { ...BASE, plan_mode_allowed: false } }))
    await renderRoute(PAGE, MANAGER)
    const form = await panel()
    await form.findByRole("checkbox", { name: /İK politikaları/ })
    const planning = form.getByRole("switch", { name: "Planlama" })
    expect(planning).not.toBeChecked()
    expect(planning).toHaveAccessibleDescription(
      "Çok adımlı işlerde gerektiğinde plan çıkarır ve adım adım yürütür. Kapalıyken genel asistan plan yapmaz."
    )

    await userEvent.click(planning)
    await userEvent.click(form.getByRole("button", { name: "Kaydet" }))
    await waitFor(() => expect(bodyOf(fetch, SETTINGS)).toBeDefined())
    expect(bodyOf(fetch, SETTINGS)).toEqual({ ...BASE_BODY, plan_mode_allowed: true })
    expect(bodyOf(fetch, LINKS)).toBeUndefined()
  })

  it("planlama kapatılınca gövdede false", async () => {
    const fetch = stubApi(full())
    await renderRoute(PAGE, MANAGER)
    const form = await panel()
    await form.findByRole("checkbox", { name: /İK politikaları/ })
    await userEvent.click(form.getByRole("switch", { name: "Planlama" }))
    await userEvent.click(form.getByRole("button", { name: "Kaydet" }))
    await waitFor(() => expect(bodyOf(fetch, SETTINGS)).toMatchObject({ plan_mode_allowed: false }))
  })
})

describe("Genel asistan ayarı › Genel sohbette düşünme (RE)", () => {
  const STRONG = {
    role: "strong",
    name: "hisar-qwen4-35b-a3b",
    context: 65536,
    reasoning: { levels: ["none", "low", "high", "xhigh"], default: "none", suggested: "high" },
  }
  const PLAIN = { role: "strong", name: "hisar-qwen2.5-14b", context: 32768 }
  const field = (form: Awaited<ReturnType<typeof panel>>) =>
    form.findByRole("combobox", { name: "Genel sohbette düşünme" })

  it("varsayılan model varsayılanı (Kapalı); seçilen seviye PUT'ta gider", async () => {
    const fetch = stubApi(full({ "/models": [STRONG] }))
    await renderRoute(PAGE, MANAGER)
    const form = await panel()
    const select = await field(form)
    expect(select).toHaveValue("")
    expect(within(select).getAllByRole("option")[0]).toHaveTextContent("Model varsayılanı (Kapalı)")
    // Kurumun seçimi kişinin başlangıç değeri (GDS)
    expect(select).toHaveAccessibleDescription(
      "Kişiler sohbette kendileri değiştirebilir; bu seçim onların başlangıç değeridir."
    )
    await userEvent.selectOptions(select, "low")
    await userEvent.click(form.getByRole("button", { name: "Kaydet" }))
    await waitFor(() => expect(bodyOf(fetch, SETTINGS)).toMatchObject({ reasoning_effort: "low" }))
  })

  it("boş seçim null gönderir (boşaltır)", async () => {
    const fetch = stubApi(full({ [SETTINGS]: { ...BASE, reasoning_effort: "high" }, "/models": [STRONG] }))
    await renderRoute(PAGE, MANAGER)
    const form = await panel()
    const select = await field(form)
    expect(select).toHaveValue("high")
    await userEvent.selectOptions(select, "")
    await userEvent.click(form.getByRole("button", { name: "Kaydet" }))
    await waitFor(() => expect(bodyOf(fetch, SETTINGS)).toMatchObject({ reasoning_effort: null }))
  })

  it("yeteneği olmayan modelde alan yok; PUT'a anahtar gitmez (kayıtlı değer değişmez)", async () => {
    const fetch = stubApi(full({ "/models": [PLAIN] }))
    await renderRoute(PAGE, MANAGER)
    const form = await panel()
    await form.findByRole("checkbox", { name: /İK politikaları/ })
    expect(form.queryByRole("combobox", { name: "Genel sohbette düşünme" })).toBeNull()
    await userEvent.click(form.getByRole("switch", { name: "Kişisel bellek" }))
    await userEvent.click(form.getByRole("button", { name: "Kaydet" }))
    await waitFor(() => expect(bodyOf(fetch, SETTINGS)).toBeDefined())
    expect(bodyOf(fetch, SETTINGS)).not.toHaveProperty("reasoning_effort")
  })

  it("422: desteklenmeyen seviye alanın altında Türkçe", async () => {
    let calls = 0
    const rejected = {
      status: 422,
      body: {
        error: {
          code: "validation_error",
          message: "x",
          request_id: "r",
          details: [{ field: "reasoning_effort", issue: "unsupported" }],
        },
      },
    }
    stubApi(full({ [SETTINGS]: () => (calls++ === 0 ? BASE : rejected), "/models": [STRONG] }))
    await renderRoute(PAGE, MANAGER)
    const form = await panel()
    await userEvent.selectOptions(await field(form), "xhigh")
    await userEvent.click(form.getByRole("button", { name: "Kaydet" }))
    expect(await form.findByText("Bu model bu düşünme seviyesini desteklemiyor")).toBeInTheDocument()
  })
})
