/** Araç kullanım sınırları kartı (DYS): Ayarlar › Asistanlar gerçek rota ağacıyla. Dört durum, aralık ve sıra iletisi
 * istek gitmeden, rozetler, "Sınırsız", salt okunur görünüm, izin ve arama. */
import { screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, describe, expect, it, vi } from "vitest"

import { PENDING, apiError, me, renderRoute, stubApi } from "@/test/app-router"
import type { ToolLimit } from "../types"

const PAGE = "/settings?section=assistants"
const PATH = "/tenants/me/tool-limits"
const OWNER = me(["studio.assistants.manage", "harness.tasks.limits"])
const TOTAL = "Bir cevapta toplam araç çağrısı"
const PER_TOOL = "Aynı aracın bir cevapta çağrısı"
type Over = Partial<ToolLimit>
const limits = (total: Over = {}, perTool: Over = {}): ToolLimit[] => [
  { key: "agent_tool_calls_per_run", value: 30, default: 30, min: 5, max: 100, editable: true, set_by: null, ...total },
  { key: "agent_calls_per_tool", value: 15, default: 15, min: 2, max: 50, editable: true, set_by: null, ...perTool },
]

/** Yazma ucu yanıttaki satırı da değiştirir; kart yeniden okur. */
async function open(rows: ToolLimit[], user = OWNER) {
  let current = rows
  const put = (key: string, over: (r: ToolLimit) => Over) => () => {
    current = current.map((r) => (r.key === key ? { ...r, ...over(r) } : r))
    return null
  }
  const fetch = stubApi({
    [PATH]: () => current,
    [`${PATH}/agent_tool_calls_per_run`]: put("agent_tool_calls_per_run", () => ({ value: 50, set_by: "tenant" })),
    [`${PATH}/agent_calls_per_tool`]: put("agent_calls_per_tool", () => ({ value: 30, set_by: "tenant" })),
    [`${PATH}/agent_calls_per_tool/reset`]: put("agent_calls_per_tool", (r) => ({ value: r.default, set_by: null })),
  })
  await renderRoute(PAGE, user)
  await screen.findByText(TOTAL)
  const writes = () =>
    fetch.mock.calls.flatMap(([url, init]: unknown[]) => {
      const { method = "GET", body } = (init ?? {}) as RequestInit
      const path = String(url).split(PATH)[1]
      return method === "GET" || path === undefined ? [] : [[method, path, JSON.parse(String(body)) as unknown]]
    })
  return { writes, user: userEvent.setup() }
}
const row = (label: string) => within(screen.getByText(label).closest("li")!)
const box = (label: string) => row(label).getByRole("spinbutton")
const button = (label: string, name = "Kaydet") => row(label).getByRole("button", { name })
async function type(user: ReturnType<typeof userEvent.setup>, label: string, value: string) {
  await user.clear(box(label))
  await user.type(box(label), value)
}

afterEach(() => vi.unstubAllGlobals())

describe("araç kullanım sınırları", () => {
  it("yükleniyor: başlık ve iskelet, satır yok", async () => {
    stubApi({ [PATH]: PENDING })
    await renderRoute(PAGE, OWNER)
    const card = within(await screen.findByRole("region", { name: "Araç kullanım sınırları" }))
    expect(card.getByRole("status")).toHaveTextContent("Yükleniyor…")
    expect(card.queryByRole("list")).toBeNull()
  })

  it("boş: satır gelmezse ne yapılacağı söylenir", async () => {
    stubApi({ [PATH]: [] })
    await renderRoute(PAGE, OWNER)
    expect(await screen.findByText("Gösterilecek araç sınırı yok. Platform yöneticine sor.")).toBeInTheDocument()
  })

  it("hata: Türkçe mesaj ve tekrar dene", async () => {
    stubApi({ [PATH]: apiError(403, "forbidden") })
    await renderRoute(PAGE, OWNER)
    const card = within(await screen.findByRole("region", { name: "Araç kullanım sınırları" }))
    const alert = await card.findByRole("alert")
    expect(alert).toHaveTextContent("Bu işlem için yetkin yok")
    expect(within(alert).getByRole("button", { name: "Tekrar dene" })).toBeInTheDocument()
  })

  it("dolu: değerler, sunucudan gelen aralık ve varsayılan, onaylı not ve sayım cümlesi", async () => {
    await open(limits({}, { value: 6, default: 6 }))
    expect(box(TOTAL)).toHaveValue(30)
    expect(box(PER_TOOL)).toHaveValue(6)
    expect(box(TOTAL)).toHaveAccessibleDescription(/aralık 5–100 · varsayılan 30/)
    expect(box(PER_TOOL)).toHaveAccessibleDescription(/aralık 2–50 · varsayılan 6/)
    expect(button(TOTAL)).toBeDisabled()
    expect(screen.getByText(/Onayından sonra süren işte sayım yeniden başlar\.$/)).toBeInTheDocument()
    expect(
      screen.getByText(
        "Her asistanın ayrıca kendi araç turu sınırı vardır (varsayılan 8). Hangisi önce dolarsa o geçerlidir. Değiştirmek için: Asistanı düzenle › Davranış › Araç turu sınırı."
      )
    ).toBeInTheDocument()
  })

  it("kaydeder; kutu ve rozet sunucudan yenilenir", async () => {
    const { writes, user } = await open(limits())
    await type(user, TOTAL, "50")
    await user.click(button(TOTAL))
    expect(await row(TOTAL).findByText("Kurum değiştirdi")).toBeInTheDocument()
    expect(writes()).toEqual([["PUT", "/agent_tool_calls_per_run", { value: 50 }]])
    expect(box(TOTAL)).toHaveValue(50)
    expect(button(TOTAL)).toBeDisabled()
    // Öteki satır yeni toplama göre denetlenir
    await type(user, PER_TOOL, "45")
    expect(button(PER_TOOL)).toBeEnabled()
  })

  it("aralık dışı: satırda söylenir, istek gitmez", async () => {
    const { writes, user } = await open(limits())
    for (const value of ["4", "101", "7.5"]) {
      await type(user, TOTAL, value)
      expect(row(TOTAL).getByRole("alert")).toHaveTextContent("5 ile 100 arasında bir sayı yaz.")
      expect(box(TOTAL)).toBeInvalid()
      expect(button(TOTAL)).toBeDisabled()
    }
    expect(writes()).toEqual([])
  })

  it("sıra iki yönde istek gitmeden söylenir; eşitlik geçer", async () => {
    const { writes, user } = await open(limits())
    await type(user, PER_TOOL, "31")
    expect(row(PER_TOOL).getByRole("alert")).toHaveTextContent(
      "Toplam çağrı sınırından (30) büyük olamaz; önce toplamı yükselt."
    )
    expect(button(PER_TOOL)).toBeDisabled()
    await type(user, PER_TOOL, "30")
    expect(row(PER_TOOL).queryByRole("alert")).toBeNull()
    expect(button(PER_TOOL)).toBeEnabled()
    await type(user, TOTAL, "14")
    expect(row(TOTAL).getByRole("alert")).toHaveTextContent(
      "Aynı aracın sınırından (15) küçük olamaz; önce aynı aracın sınırını düşür."
    )
    expect(button(TOTAL)).toBeDisabled()
    expect(writes()).toEqual([])
  })

  it("varsayılana dönüş sırayı bozacaksa istek gitmez; yazınca ileti kalkar", async () => {
    const { writes, user } = await open(limits({ value: 60, set_by: "tenant" }, { value: 40, set_by: "tenant" }))
    await user.click(button(TOTAL, "Varsayılana dön"))
    expect(row(TOTAL).getByRole("alert")).toHaveTextContent(
      "Varsayılana dönülemedi. Aynı aracın sınırından (40) küçük olamaz; önce aynı aracın sınırını düşür."
    )
    expect(writes()).toEqual([])
    await type(user, TOTAL, "70")
    expect(row(TOTAL).queryByRole("alert")).toBeNull()
    await user.click(button(PER_TOOL, "Varsayılana dön"))
    await waitFor(() => expect(box(PER_TOOL)).toHaveValue(15))
    expect(writes()).toEqual([["POST", "/agent_calls_per_tool/reset", {}]])
  })

  it("toplam kurumca düşükse aynı araç varsayılana dönemez: önce toplam yükselir", async () => {
    const { writes, user } = await open(limits({ value: 10, set_by: "tenant" }, { value: 5, set_by: "tenant" }))
    await user.click(button(PER_TOOL, "Varsayılana dön"))
    expect(row(PER_TOOL).getByRole("alert")).toHaveTextContent(
      "Varsayılana dönülemedi. Toplam çağrı sınırından (10) büyük olamaz; önce toplamı yükselt."
    )
    expect(writes()).toEqual([])
  })

  it("operatör sırayı bozmuşsa değer olduğu gibi; kurum yalnız düzelten değeri yazar", async () => {
    const { writes, user } = await open(limits({}, { value: 40, set_by: "operator" }))
    expect(box(PER_TOOL)).toHaveValue(40)
    expect(row(PER_TOOL).queryByRole("alert")).toBeNull()
    await type(user, PER_TOOL, "35")
    expect(row(PER_TOOL).getByRole("alert")).toHaveTextContent("Toplam çağrı sınırından (30) büyük olamaz")
    expect(button(PER_TOOL)).toBeDisabled()
    await type(user, PER_TOOL, "30")
    await user.click(button(PER_TOOL))
    await waitFor(() => expect(writes()).toEqual([["PUT", "/agent_calls_per_tool", { value: 30 }]]))
  })

  it("operatör sınırı kaldırmışsa Sınırsız, kutu boş; geçerli sayı yazılınca kaydedilir", async () => {
    const { user } = await open(limits({ value: 0, set_by: "operator" }, { value: 40 }))
    expect(row(TOTAL).getByText("Operatör ayarladı")).toBeInTheDocument()
    expect(row(TOTAL).queryByRole("button", { name: "Varsayılana dön" })).toBeNull()
    expect(box(TOTAL)).toHaveValue(null)
    expect(box(TOTAL)).toHaveAttribute("placeholder", "Sınırsız")
    expect(box(TOTAL)).toBeValid()
    expect(box(TOTAL)).toHaveAccessibleDescription(/5–100 arasında kalır; bu değere kendin dönemezsin/)
    expect(button(TOTAL)).toBeDisabled()
    // Toplam sınırsızken sıra kuralı uygulanmaz
    await type(user, PER_TOOL, "50")
    expect(row(PER_TOOL).queryByRole("alert")).toBeNull()
    await type(user, TOTAL, "39")
    expect(row(TOTAL).getByRole("alert")).toHaveTextContent("Aynı aracın sınırından (40) küçük olamaz")
    await type(user, TOTAL, "50")
    expect(button(TOTAL)).toBeEnabled()
  })

  it("sunucu reddederse ileti Türkçe", async () => {
    stubApi({ [PATH]: limits(), [`${PATH}/agent_calls_per_tool`]: apiError(400, "limit_invalid_value") })
    await renderRoute(PAGE, OWNER)
    await screen.findByText(PER_TOOL)
    const user = userEvent.setup()
    await type(user, PER_TOOL, "20")
    await user.click(button(PER_TOOL))
    expect(await screen.findByText("Değer izin verilen sınırların dışında.")).toBeInTheDocument()
  })

  it("salt okunur: değerler ve rozet görünür, kutu ve düğme yok", async () => {
    await open(limits({ value: 0, editable: false, set_by: "operator" }, { value: 20, editable: false }), OWNER)
    expect(row(TOTAL).getByText("Sınırsız")).toBeInTheDocument()
    expect(row(TOTAL).getByText("Operatör ayarladı")).toBeInTheDocument()
    expect(row(PER_TOOL).getByText("20")).toBeInTheDocument()
    expect(row(TOTAL).queryByRole("spinbutton")).toBeNull()
    expect(row(PER_TOOL).queryByRole("button")).toBeNull()
  })

  it("asistan yönetemeyen kişide kart yok, istek gitmez", async () => {
    const fetch = stubApi({})
    await renderRoute(PAGE, me(["studio.assistants.publish", "harness.tasks.limits"]))
    expect(await screen.findByText(/^Bu ayarlar kurumundaki bütün asistanlar için geçerli/)).toBeInTheDocument()
    expect(screen.queryByRole("region", { name: "Araç kullanım sınırları" })).toBeNull()
    expect(fetch.mock.calls.some(([url]: unknown[]) => String(url).includes(PATH))).toBe(false)
  })

  it("ayar aramasında çıkar", async () => {
    stubApi({})
    await renderRoute("/settings?q=araç çağrısı", OWNER)
    const results = await screen.findByRole("list", { name: "Arama sonuçları" })
    expect(within(results).getByRole("button", { name: /Araç kullanım sınırları/ })).toBeInTheDocument()
  })
})
