/** Ayarlar › Kurum › Kurum logosu (IKK): dört durum, hemen yükleme, kaldırma, izin; gerçek rota ağacıyla. */
import { fireEvent, screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, describe, expect, it, vi } from "vitest"

import { ApiError } from "@/lib/api-error"
import { PENDING, apiError, content, me, renderRoute, stubApi } from "@/test/app-router"

const upload = vi.hoisted(() => vi.fn())
vi.mock("@/lib/api-client", async (original) => ({ ...(await original<object>()), apiUpload: upload }))

const PAGE = "/settings?section=org"
const ADMIN = me(["platform.settings.manage", "conversations.chat.use"])
const LOGO = "/tenants/me/logo"
const tenant = (logo: string | null) => ({
  name: "Örnek A.Ş.",
  timezone: "Europe/Istanbul",
  setup_state: "done",
  limits: {},
  logo,
})
const card = async () => within(await screen.findByRole("region", { name: "Kurum logosu" }))
function choose(name: string, type: string, size = 1) {
  const input = document.querySelector<HTMLInputElement>("#tenant-logo input[type=file]")
  if (!input) throw new Error("dosya alanı yok")
  fireEvent.change(input, { target: { files: [new File([new Uint8Array(size)], name, { type })] } })
}

afterEach(() => {
  vi.unstubAllGlobals()
  vi.clearAllMocks()
})

describe("Ayarlar › Kurum › Kurum logosu", () => {
  it("yükleniyor: kart yok; hata: Türkçe mesaj ve tekrar dene", async () => {
    stubApi({ "/tenants/me": PENDING })
    const { unmount } = await renderRoute(PAGE, ADMIN)
    expect((await content()).getAllByRole("status").length).toBeGreaterThan(0)
    expect(screen.queryByRole("region", { name: "Kurum logosu" })).toBeNull()
    unmount()
    stubApi({ "/tenants/me": apiError(500, "internal_error") })
    await renderRoute(PAGE, ADMIN)
    const [alert] = await screen.findAllByRole("alert")
    expect(within(alert).getByRole("button", { name: "Tekrar dene" })).toBeInTheDocument()
  })

  it("boş: logo yok; seçilince yüklenir ve kartta görünür", async () => {
    let logo: string | null = null
    stubApi({ "/tenants/me": () => tenant(logo) })
    upload.mockImplementation(() => Promise.resolve({ logo: (logo = "v1") }))
    await renderRoute(PAGE, ADMIN)
    const region = await card()
    expect(region.getByText("Logo yok")).toBeInTheDocument()
    expect(region.queryByRole("button", { name: "Kaldır" })).toBeNull()
    choose("logo.png", "image/png")
    expect(await region.findByRole("img", { name: "Kurum logosu" })).toHaveAttribute(
      "src",
      expect.stringContaining("logo.webp?v=v1")
    )
    expect(upload.mock.calls[0]).toEqual([LOGO, expect.any(File), expect.objectContaining({ method: "PUT" })])
  })

  it("dolu: kaldırınca boş karta döner", async () => {
    let logo: string | null = "v1"
    const fetch = stubApi({ "/tenants/me": () => tenant(logo), [LOGO]: () => ((logo = null), {}) })
    await renderRoute(PAGE, ADMIN)
    const region = await card()
    expect(region.getByRole("button", { name: "Logoyu değiştir" })).toBeInTheDocument()
    await userEvent.click(region.getByRole("button", { name: "Kaldır" }))
    expect(await region.findByText("Logo yok")).toBeInTheDocument()
    expect(fetch.mock.calls.some((c: unknown[]) => (c[1] as RequestInit | undefined)?.method === "DELETE")).toBe(true)
  })

  it("tür ve boyut göndermeden, sunucu reddi yanıttan söylenir", async () => {
    stubApi({ "/tenants/me": tenant(null) })
    await renderRoute(PAGE, ADMIN)
    const region = await card()
    choose("logo.svg", "image/svg+xml")
    expect(await region.findByRole("alert")).toHaveTextContent("Logo PNG, JPEG ya da WebP olmalı.")
    choose("logo.png", "image/png", 2 * 1024 * 1024 + 1)
    expect(region.getByRole("alert")).toHaveTextContent(/2\sMB sınırını aşıyor/)
    expect(upload).not.toHaveBeenCalled()
    upload.mockImplementation(() => Promise.reject(new ApiError(422, "tenant_logo_invalid", null)))
    choose("logo.png", "image/png")
    await waitFor(() => expect(region.getByRole("alert")).not.toHaveTextContent(/sınırını aşıyor/))
  })

  it("kurum ayarı izni olmayan kartı görmez", async () => {
    stubApi({ "/tenants/me": tenant("v1") })
    await renderRoute(PAGE, me(["platform.sso.view", "conversations.chat.use"]))
    await screen.findByRole("heading", { name: "Kurumsal giriş (SSO)" })
    expect(screen.queryByRole("region", { name: "Kurum logosu" })).toBeNull()
  })
})
