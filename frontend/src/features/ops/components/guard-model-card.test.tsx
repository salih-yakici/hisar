import { screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, describe, expect, it, vi } from "vitest"

import type { OpsGuardModel } from "@/features/ops/types"
import { PENDING, apiError, me, renderRoute, stubApi } from "@/test/app-router"

vi.mock("@/lib/ops-host", () => ({ isOpsHost: () => true }))

const PAGE = "/ops/models"
const GUARD = "/ops/guard/model"
const OPS_ME = { "/ops/me": { currency: "TRY", email: "op@hisar.test", roles: ["platform-operator"] } }

const guard = (over: Partial<OpsGuardModel> = {}): OpsGuardModel => ({
  model: "qwen4",
  name: "Qwen4 35B-A3B",
  choices: [
    { key: "qwen4", name: "Qwen4 35B-A3B" },
    { key: "qwen25", name: "Qwen 2.5 14B" },
  ],
  changes: [{ model: "qwen4", changed_at: "2026-12-08T09:00:00Z", changed_by: "ops:op@hisar.test" }],
  health: { reachable: true, judge_healthy: true, judge_error_at: null, judge_error_reason: null },
  ...over,
})

const card = async () => within(await screen.findByRole("region", { name: "Koruma modeli" }))

const reply = (status: number, b: unknown) =>
  Promise.resolve(new Response(JSON.stringify(b), { status, headers: { "content-type": "application/json" } }))

/** Kart uçları: GET koruma modeli, PUT yanıtı `put`; öteki uçlar dönmez. */
function stubGuard(put: { status: number; body: unknown }) {
  const fetch = vi.fn((input: string, init?: RequestInit) => {
    const path = new URL(input, "http://localhost").pathname
    if (path.endsWith(GUARD) && init?.method === "PUT") return reply(put.status, put.body)
    if (path.endsWith(GUARD)) return reply(200, guard())
    if (path.endsWith("/ops/me")) return reply(200, OPS_ME["/ops/me"])
    return new Promise<Response>(() => {})
  })
  vi.stubGlobal("fetch", fetch)
  return fetch
}

afterEach(() => vi.unstubAllGlobals())

describe("konsol › Koruma modeli kartı (KS)", () => {
  it("seçim: geçerli model seçili, değiştirip kaydedince PUT gövdesi", async () => {
    const fetch = stubGuard({ status: 200, body: guard({ model: "qwen25", name: "Qwen 2.5 14B" }) })
    await renderRoute(PAGE, me([]))
    const c = await card()
    const select = await c.findByRole("combobox", { name: "Model" })
    expect(select).toHaveValue("qwen4")
    expect(c.getByText("Sağlıklı")).toBeInTheDocument()
    expect(c.getByText(/Son değişiklik:.*ops:op@hisar.test/)).toBeInTheDocument()
    await userEvent.selectOptions(select, "qwen25")
    await userEvent.click(c.getByRole("button", { name: "Kaydet" }))
    await waitFor(() => {
      const put = fetch.mock.calls.find(([u, init]) => u.endsWith(GUARD) && init?.method === "PUT")
      expect(put?.[1]?.body).toBe(JSON.stringify({ model: "qwen25" }))
    })
  })

  it("Kapalı: seçim boş, rozet Kapalı, uyarı yok; Kapalı seçilince model null gider", async () => {
    stubApi({ ...OPS_ME, [PAGE]: PENDING, [GUARD]: guard({ model: null, name: null }) })
    await renderRoute(PAGE, me([]))
    const c = await card()
    expect(await c.findByRole("combobox", { name: "Model" })).toHaveValue("")
    expect(c.getByText("Kapalı")).toBeInTheDocument()
    expect(c.queryByRole("alert")).toBeNull()
  })

  it("sağlıksız: yargıç yanıt vermiyor uyarısı ve son hata zamanı", async () => {
    stubApi({
      ...OPS_ME,
      [PAGE]: PENDING,
      [GUARD]: guard({
        health: {
          reachable: true,
          judge_healthy: false,
          judge_error_at: "2026-12-09T10:00:00Z",
          judge_error_reason: "timeout",
        },
      }),
    })
    await renderRoute(PAGE, me([]))
    const c = await card()
    const alert = await c.findByRole("alert")
    expect(alert).toHaveTextContent("Koruma modeli yanıt vermiyor; istekler anlamsal denetimsiz geçiyor.")
    expect(alert).toHaveTextContent("Son hata:")
    expect(c.getByText("Sağlıksız")).toBeInTheDocument()
  })

  it("hata: yükleme hatasında tekrar dene; kayıt hatası alana yazılır", async () => {
    stubApi({ ...OPS_ME, [PAGE]: PENDING, [GUARD]: apiError(403, "forbidden") })
    const view = await renderRoute(PAGE, me([]))
    const alert = await (await card()).findByRole("alert")
    expect(alert).toHaveTextContent("Bu işlem için yetkin yok")
    expect(within(alert).getByRole("button", { name: "Tekrar dene" })).toBeInTheDocument()
    view.unmount()
    vi.unstubAllGlobals()

    stubGuard({ status: 422, body: { error: { code: "guard_model_not_available", message: "x", request_id: "r" } } })
    await renderRoute(PAGE, me([]))
    const c = await card()
    await userEvent.selectOptions(await c.findByRole("combobox", { name: "Model" }), "qwen25")
    await userEvent.click(c.getByRole("button", { name: "Kaydet" }))
    expect(await c.findByText(/yalnızca açık bir sohbet modeli seçilebilir/)).toBeInTheDocument()
  })
})
