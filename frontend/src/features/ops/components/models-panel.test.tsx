import { screen, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, describe, expect, it, vi } from "vitest"

import { PENDING, apiError, content, me, renderRoute, stubApi } from "@/test/app-router"
import type { components } from "@/lib/ops-api-types.gen"

// Konsol yalnızca ops ana makinesinde açılır (ADR-029); jsdom'un adı localhost
vi.mock("@/lib/ops-host", () => ({ isOpsHost: () => true }))

type OpsModel = components["schemas"]["OpsModelOut"]

const PAGE = "/ops/models"
const OPS_ME = { "/ops/me": { currency: "TRY", email: "op@hisar.test", roles: ["platform-operator"] } }

const model = (over: Partial<OpsModel>): OpsModel => ({
  model: "qwen3.8-27b",
  key: "qwen3_8_27b",
  kind: "chat",
  state: "active",
  customer: true,
  roles: ["strong"],
  aliases: ["bp-strong"],
  gpu_share: 0.71,
  context: 32768,
  replacement: null,
  retired_on: null,
  ...over,
})

const CATALOG = {
  backend: "vllm",
  share_total: 0.92,
  models: [
    model({}),
    model({ model: "qwen4-35b-a3b", key: "qwen4", state: "standby", roles: [], aliases: [], gpu_share: 0.7 }),
    model({
      model: "qwen2.5-14b",
      key: "qwen2_5",
      state: "retired",
      roles: [],
      aliases: [],
      gpu_share: null,
      context: null,
      replacement: "qwen3.8-27b",
      retired_on: "2026-12-01",
    }),
  ],
}

afterEach(() => {
  vi.unstubAllGlobals()
  vi.unstubAllEnvs()
})

describe("konsol Modeller sayfası (MY adım 7)", () => {
  it("yükleniyor: iskelet", async () => {
    stubApi({ ...OPS_ME, [PAGE]: PENDING })
    await renderRoute(PAGE, me([]))
    const page = await content()
    expect(await page.findByRole("heading", { name: "Modeller" })).toBeInTheDocument()
    expect(document.getElementById("content")?.querySelector("[data-slot=skeleton]")).not.toBeNull()
    expect(page.queryByRole("table")).not.toBeInTheDocument()
  })

  it("hata: Türkçe mesaj ve tekrar dene", async () => {
    const fetch = stubApi({ ...OPS_ME, [PAGE]: apiError(403, "forbidden") })
    await renderRoute(PAGE, me([]))
    const alert = await (await content()).findByRole("alert")
    expect(alert).toHaveTextContent("Bu işlem için yetkin yok")
    const calls = () => fetch.mock.calls.filter(([u]) => String(u).endsWith(PAGE)).length
    const before = calls()
    await userEvent.click(within(alert).getByRole("button", { name: "Tekrar dene" }))
    expect(calls()).toBe(before + 1)
  })

  it("boş: ne yapılacağını söyler", async () => {
    stubApi({ ...OPS_ME, [PAGE]: { backend: "ollama", share_total: 0, models: [] } })
    await renderRoute(PAGE, me([]))
    const page = await content()
    expect(await page.findByText(/Katalogda model yok/)).toHaveTextContent("Yaşam döngüsü › Ekle")
    expect(page.queryByRole("table")).not.toBeInTheDocument()
  })

  it("dolu: üç durum rozet metniyle, rol adı yok, emekli satırda yerine geçen ad ve boş pay / bağlam", async () => {
    // Saatsiz emeklilik tarihi UTC'nin batısında da aynı gün (bir gün önceye kaymaz)
    vi.stubEnv("TZ", "America/New_York")
    stubApi({ ...OPS_ME, [PAGE]: CATALOG })
    await renderRoute(PAGE, me([]))
    const page = await content()
    const table = await page.findByRole("table", { name: "Modeller" })
    expect(page.getByText(/Etkin modellerin GPU payı: %92 · Arka uç: vllm/)).toBeInTheDocument()

    const [, active, standby, retired] = within(table).getAllByRole("row")
    expect(within(active).getByText("Etkin")).toBeInTheDocument()
    // Rol adı (strong, medium…) görünmez; model adı görünür (MAY)
    expect(within(active).getByText("qwen3.8-27b")).toBeInTheDocument()
    expect(within(active).queryByText("strong")).not.toBeInTheDocument()
    expect(within(table).queryByRole("columnheader", { name: "Roller" })).not.toBeInTheDocument()
    expect(within(active).getByText("bp-strong")).toBeInTheDocument()
    expect(within(active).getByText("%71")).toBeInTheDocument()
    expect(within(standby).getByText("Beklemede")).toBeInTheDocument()
    expect(within(standby).getByText("qwen4-35b-a3b")).toBeInTheDocument()

    expect(within(retired).getByText("Emekli")).toBeInTheDocument()
    expect(within(retired).getByText("Yerine: qwen3.8-27b")).toBeInTheDocument()
    const cells = within(retired).getAllByRole("cell")
    expect(cells[4]).toHaveTextContent("—")
    expect(cells[5]).toHaveTextContent("—")
    expect(cells[6]).toHaveTextContent("1 Ara 2026")

    // Dar ekran kartları aynı satırları taşır (CSS ile seçilir; jsdom ikisini de çizer)
    const cards = within(page.getByRole("list", { name: "Modeller" })).getAllByRole("listitem")
    expect(cards).toHaveLength(3)
    expect(within(cards[0]).queryByText("Roller")).not.toBeInTheDocument()
    expect(within(cards[0]).queryByText("strong")).not.toBeInTheDocument()
    expect(within(cards[2]).getByText("Emekli")).toBeInTheDocument()
    expect(within(cards[2]).getByText("Yerine: qwen3.8-27b")).toBeInTheDocument()
  })

  it("gezinmede Katalog altında Modeller bağlantısı", async () => {
    stubApi({ ...OPS_ME, [PAGE]: CATALOG })
    await renderRoute(PAGE, me([]))
    expect(await screen.findByRole("link", { name: "Modeller" })).toHaveAttribute("href", "/ops/models")
  })
})
