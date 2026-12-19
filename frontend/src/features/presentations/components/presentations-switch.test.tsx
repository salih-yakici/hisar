/** Kurumda sunum hazırlama anahtarı (GY 9c), bileşen düzeyinde izinsiz görünüm: bugünkü tek kullanım paneli izinle
 * gösterdiği için rota testleri bu dala ulaşmaz; bileşen başka yerde izinsiz kullanılırsa savunma burada. */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest"

import { PresentationsSwitch } from "@/features/presentations/components/presentations-switch"
import { stubApi } from "@/test/app-router"

const SETTING = "/tenants/me/presentations"

// Switch boyutu ResizeObserver ile izler; jsdom'da yok
beforeEach(() =>
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe() {}
      unobserve() {}
      disconnect() {}
    }
  )
)
afterEach(() => vi.unstubAllGlobals())

describe("PresentationsSwitch › izinsiz", () => {
  it("canEdit=false: anahtar pasif, açıklama görünür, kaydet yok ve istek gönderilmez", async () => {
    const fetch = stubApi({ "/tenants/me": { limits: { presentations_allowed: 1 } } })
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    render(
      <QueryClientProvider client={client}>
        <PresentationsSwitch canEdit={false} />
      </QueryClientProvider>
    )

    const toggle = await screen.findByRole("switch", { name: "Kurumda sunum hazırlama" })
    expect(toggle).toBeChecked()
    expect(toggle).toBeDisabled()
    expect(screen.getByText("Bu ayarı sunum şablonlarını yönetme izni olan kişi değiştirir.")).toBeInTheDocument()

    await userEvent.setup().click(toggle)
    expect(toggle).toBeChecked()
    expect(screen.queryByRole("button", { name: "Kaydet" })).toBeNull()
    expect(screen.queryByRole("textbox", { name: "Gerekçe (isteğe bağlı)" })).toBeNull()
    expect(fetch.mock.calls.some(([url]: unknown[]) => String(url).endsWith(SETTING))).toBe(false)
  })
})
