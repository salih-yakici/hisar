/** Belleğim › "Genel sohbette hatırla" (GY kabul 5): kurum genel sohbet belleğine izin veriyorsa görünür, varsayılan
 * kapalı; yazım yalnızca değişen alanı taşır, öbür alan korunur. */
import { act, screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, describe, expect, it, vi } from "vitest"

import { me, renderRoute, stubApi, type Routes } from "@/test/app-router"

const PAGE = "/settings?section=memory"
const MEMBER = me(["harness.memory.personal", "conversations.chat.use"])
const GENERAL = {
  enabled: true,
  instructions: "",
  changed_by: null,
  changed_at: null,
  code_exec: true,
  file_upload: true,
  documents: true,
  user_memory: true,
  web_search: false,
}
const routes = (over: Routes = {}): Routes => ({
  "/memory": [],
  "/memory/settings": { off: false },
  "/tenants/me/general-assistant": GENERAL,
  ...over,
})
const putBodies = (fetch: ReturnType<typeof stubApi>) =>
  fetch.mock.calls
    .filter(
      ([url, init]: unknown[]) => String(url).endsWith("/memory/settings") && (init as RequestInit)?.method === "PUT"
    )
    .map(([, init]: unknown[]) => JSON.parse(String((init as RequestInit).body)) as unknown)

afterEach(() => vi.unstubAllGlobals())

describe("Belleğim › genel sohbet", () => {
  it("kurum izin veriyorsa anahtar görünür, kayıt yokken kapalı; açınca off korunur", async () => {
    const fetch = stubApi(routes())
    await renderRoute(PAGE, MEMBER)
    const toggle = await screen.findByRole("switch", { name: "Genel sohbette hatırla" })
    await waitFor(() => expect(toggle).toBeEnabled())
    expect(toggle).not.toBeChecked()
    await userEvent.click(toggle)
    await waitFor(() => expect(putBodies(fetch)).toEqual([{ off: false, general_chat: true }]))
  })

  it("genel bellek açıkken ana anahtarı kapatmak yalnızca off'u yazar", async () => {
    const fetch = stubApi(routes({ "/memory/settings": { off: false, general_chat: true } }))
    await renderRoute(PAGE, MEMBER)
    expect(await screen.findByRole("switch", { name: "Genel sohbette hatırla" })).toBeChecked()
    await userEvent.click(screen.getByRole("switch", { name: "Asistanlar benim için not tutabilir" }))
    await waitFor(() => expect(putBodies(fetch)).toEqual([{ off: true }]))
  })

  it("bellek kapalıyken genel anahtar devre dışı ve neden söylenir", async () => {
    stubApi(routes({ "/memory/settings": { off: true, general_chat: true } }))
    await renderRoute(PAGE, MEMBER)
    expect(await screen.findByRole("switch", { name: "Genel sohbette hatırla" })).toBeDisabled()
    expect(screen.getByText(/Önce asistanların not tutmasını aç/)).toBeInTheDocument()
  })

  it("kurum genel sohbet belleğini kapattıysa anahtar yok", async () => {
    const fetch = stubApi(routes({ "/tenants/me/general-assistant": { ...GENERAL, user_memory: false } }))
    await renderRoute(PAGE, MEMBER)
    await waitFor(() =>
      expect(screen.getByRole("switch", { name: "Asistanlar benim için not tutabilir" })).toBeEnabled()
    )
    await waitFor(() =>
      expect(fetch.mock.calls.some(([url]: unknown[]) => String(url).endsWith("/tenants/me/general-assistant"))).toBe(
        true
      )
    )
    // Kurum ayarının yanıtı işlensin (anahtar varsa bu arada çizilirdi)
    await act(() => new Promise((resolve) => setTimeout(resolve, 20)))
    expect(screen.queryByRole("switch", { name: "Genel sohbette hatırla" })).toBeNull()
  })
})
