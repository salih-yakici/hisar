/** Ayarlar › Kurum › Sohbette resim (GR, K4): dört durum, PUT gövdesi (gerekçe isteğe bağlı), kurum bilgisi yenilenir;
 * `platform.settings.manage` olmayan kişide bölümde yok, bileşen izinsiz kullanılırsa salt okunur. */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { render, screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, describe, expect, it, vi } from "vitest"

import { ImageInputSwitch } from "@/features/tenant/components/image-input-switch"
import { PENDING, apiError, content, me, renderRoute, stubApi } from "@/test/app-router"

const PAGE = "/settings?section=org"
const ADMIN = me(["platform.settings.manage"])
const TENANT = "/tenants/me"
const SETTING = "/tenants/me/image-input"
const SWITCH = { name: "Sohbette resim" }
/** Kurum bölümünde saat dilimi formunun da Kaydet'i var: sorgu bu formla sınırlı. */
const panel = () => within(screen.getByRole("form", SWITCH))
const tenant = (allowed?: 0 | 1) => ({
  id: "t1",
  name: "Örnek A.Ş.",
  timezone: "Europe/Istanbul",
  limits: allowed === undefined ? {} : { image_input_allowed: allowed },
})
const putBody = (fetch: ReturnType<typeof stubApi>) => {
  const call = fetch.mock.calls.find(
    ([url, init]: unknown[]) => String(url).endsWith(SETTING) && (init as RequestInit | undefined)?.method === "PUT"
  ) as [string, RequestInit] | undefined
  return call ? (JSON.parse(String(call[1].body)) as unknown) : undefined
}

afterEach(() => vi.unstubAllGlobals())

describe("Ayarlar › Kurum › Sohbette resim", () => {
  it("yükleniyor: anahtar yerine iskelet", async () => {
    stubApi({ [TENANT]: PENDING })
    await renderRoute(PAGE, ADMIN)
    const page = await content()
    expect(page.getAllByRole("status").length).toBeGreaterThan(0)
    expect(screen.queryByRole("switch", SWITCH)).toBeNull()
  })

  it("hata: kurum okunamazsa Türkçe mesaj ve tekrar dene", async () => {
    stubApi({ [TENANT]: apiError(500, "internal") })
    await renderRoute(PAGE, ADMIN)
    const alerts = await screen.findAllByRole("alert")
    expect(alerts[0]).toHaveTextContent(/Bir sorun oluştu|beklenmeyen/i)
    expect(within(alerts[0]).getByRole("button", { name: "Tekrar dene" })).toBeInTheDocument()
    expect(screen.queryByRole("switch", SWITCH)).toBeNull()
  })

  it("boş: kısıt gelmezse kapalı görünür (güvenli taraf)", async () => {
    stubApi({ [TENANT]: tenant() })
    await renderRoute(PAGE, ADMIN)
    const toggle = await screen.findByRole("switch", SWITCH)
    expect(toggle).not.toBeChecked()
    expect(toggle).toHaveAccessibleDescription("Kapalı. Kişiler sohbete resim ekleyemez.")
  })

  it("dolu: açık, not; kapatıp gerekçeyle kaydedince gövdede gerekçe ve /tenants/me yenilenir", async () => {
    let allowed: 0 | 1 = 1
    const fetch = stubApi({
      [TENANT]: () => tenant(allowed),
      [SETTING]: () => {
        allowed = 0
        return { allowed: false }
      },
    })
    await renderRoute(PAGE, ADMIN)
    const toggle = await screen.findByRole("switch", SWITCH)
    expect(toggle).toBeChecked()
    expect(toggle).toHaveAccessibleDescription(/^Açık. Kişiler sohbete PNG, JPEG ve WebP resim ekleyebilir/)
    expect(screen.getByText(/Kapatınca resim hiçbir yoldan modele gitmez/)).toBeInTheDocument()
    expect(panel().queryByRole("button", { name: "Kaydet" })).toBeNull()

    const user = userEvent.setup()
    await user.click(toggle)
    await user.type(panel().getByRole("textbox", { name: "Gerekçe (isteğe bağlı)" }), "KVKK değerlendirmesi")
    await user.click(panel().getByRole("button", { name: "Kaydet" }))
    await waitFor(() => expect(putBody(fetch)).toEqual({ allowed: false, reason: "KVKK değerlendirmesi" }))
    expect(await screen.findByText("Sohbette resim kapatıldı.")).toBeInTheDocument()
    await waitFor(() => expect(screen.getByRole("switch", SWITCH)).not.toBeChecked())
    await waitFor(() => expect(panel().queryByRole("button", { name: "Kaydet" })).toBeNull())
  })

  it("sunucu reddi formun altında Türkçe", async () => {
    stubApi({ [TENANT]: tenant(1), [SETTING]: apiError(403, "forbidden") })
    await renderRoute(PAGE, ADMIN)
    const user = userEvent.setup()
    await user.click(await screen.findByRole("switch", SWITCH))
    await user.click(panel().getByRole("button", { name: "Kaydet" }))
    expect(await screen.findByText(/Bu işlem için yetkin yok/)).toBeInTheDocument()
  })

  it("izinsiz: kurum ayarlarını yönetemeyen kişide bölümde anahtar yok", async () => {
    stubApi({ [TENANT]: tenant(1), "/tenants/me/sso": PENDING })
    await renderRoute(PAGE, me(["platform.sso.view"]))
    await content()
    expect(await screen.findByRole("heading", { level: 2, name: "Kurumsal giriş (SSO)" })).toBeInTheDocument()
    expect(screen.queryByRole("switch", SWITCH)).toBeNull()
  })

  it("izinsiz kullanım (bileşen): anahtar pasif, kimin değiştirdiği yazar, istek gönderilmez", async () => {
    const fetch = stubApi({ [TENANT]: tenant(1) })
    vi.stubGlobal(
      "ResizeObserver",
      class {
        observe() {}
        unobserve() {}
        disconnect() {}
      }
    )
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    render(
      <QueryClientProvider client={client}>
        <ImageInputSwitch canEdit={false} />
      </QueryClientProvider>
    )
    const toggle = await screen.findByRole("switch", SWITCH)
    expect(toggle).toBeDisabled()
    expect(screen.getByText("Bu ayarı kurum ayarlarını yönetme izni olan kişi değiştirir.")).toBeInTheDocument()
    await userEvent.setup().click(toggle)
    expect(toggle).toBeChecked()
    expect(screen.queryByRole("button", { name: "Kaydet" })).toBeNull()
    expect(putBody(fetch)).toBeUndefined()
  })
})
