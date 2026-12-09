import { useEffect, useState } from "react"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { createMemoryHistory, createRootRoute, createRouter, RouterProvider } from "@tanstack/react-router"
import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, describe, expect, it, vi } from "vitest"

import { stubApi } from "@/test/app-router"
import type { GuardProfile, GuardStatus } from "../types"
import { GuardProfileField } from "./guard-profile-field"

const profile = (over: Partial<GuardProfile>): GuardProfile => ({
  id: "p1",
  name: "Genel",
  is_default: true,
  policy: { mode: "enforce", refusal: null, rules: { scan_output: false } },
  created_at: "2026-12-01T09:00:00Z",
  updated_at: "2026-12-01T09:00:00Z",
  ...over,
})
const PROFILES = [
  profile({}),
  profile({
    id: "p2",
    name: "Müşteri hizmetleri",
    is_default: false,
    policy: { mode: "monitor", rules: { scan_output: false } },
  }),
]
const status = (floor_semantic: GuardStatus["floor_semantic"] = []): GuardStatus => ({
  service: {
    reachable: true,
    judge_model: "Qwen4",
    judge_healthy: true,
    judge_error_at: null,
    judge_error_reason: null,
  },
  floor_semantic,
  categories: [],
  pack_name: "KVKK",
  pack_version: 1,
  entities: [],
  limits: {},
})

const seen: { profile?: string; semantic?: boolean } = {}

function Harness({
  initial,
  semanticError,
}: {
  initial: { profile: string; semantic: boolean }
  semanticError?: string
}) {
  const [profile, setProfile] = useState(initial.profile)
  const [semantic, setSemantic] = useState(initial.semantic)
  useEffect(() => {
    seen.profile = profile
    seen.semantic = semantic
  }, [profile, semantic])
  return (
    <GuardProfileField
      profile={profile}
      onProfile={setProfile}
      semantic={semantic}
      onSemantic={setSemantic}
      semanticError={semanticError}
    />
  )
}

function renderField(
  floor: GuardStatus["floor_semantic"] = [],
  initial = { profile: "", semantic: true },
  err?: string
) {
  stubApi({ "/guardrails/profiles": PROFILES, "/guardrails/status": status(floor) })
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const router = createRouter({
    routeTree: createRootRoute({ component: () => <Harness initial={initial} semanticError={err} /> }),
    history: createMemoryHistory({ initialEntries: ["/"] }),
  })
  render(
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={router} />
    </QueryClientProvider>
  )
  return userEvent.setup()
}

afterEach(() => vi.unstubAllGlobals())

describe("asistan › Koruma profili (KS)", () => {
  it("boş seçim kurum varsayılanı; profil seçimi değere yazılır, kip rozeti görünür", async () => {
    const user = renderField()
    const select = await screen.findByRole("combobox", { name: "Koruma profili" })
    expect(select).toHaveValue("")
    expect(screen.getByRole("option", { name: "Kurum varsayılanı (Genel · Uygula)" })).toBeInTheDocument()
    await user.selectOptions(select, "p2")
    expect(seen.profile).toBe("p2")
    expect(screen.getByText("İzle")).toBeInTheDocument()
    expect(screen.getByRole("link", { name: /Koruma sayfasında düzenle/ })).toBeInTheDocument()
  })

  it("anlamsal denetim anahtarı değere yazılır", async () => {
    const user = renderField()
    const toggle = await screen.findByRole("switch", { name: /Anlamsal denetim/ })
    expect(toggle).toBeChecked()
    await user.click(toggle)
    expect(seen.semantic).toBe(false)
  })

  it("taban zorluyorsa anahtar kilitli ve açık, neden ve kategoriler yazılı", async () => {
    renderField(["threat", "hate"], { profile: "", semantic: false })
    const toggle = await screen.findByRole("switch", { name: /Anlamsal denetim/ })
    expect(toggle).toBeChecked()
    expect(toggle).toBeDisabled()
    expect(
      screen.getByText("Kurum tabanı anlamsal denetim istiyor: Tehdit / şiddet, Nefret / ayrımcılık")
    ).toBeVisible()
    expect(seen.semantic).toBe(true)
  })

  it("varsayılan profilin adı etiketle aynıysa ikinci kez yazılmaz", async () => {
    stubApi({ "/guardrails/profiles": [profile({ name: "Kurum varsayılanı" })], "/guardrails/status": status() })
    const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    const router = createRouter({
      routeTree: createRootRoute({ component: () => <Harness initial={{ profile: "", semantic: true }} /> }),
      history: createMemoryHistory({ initialEntries: ["/"] }),
    })
    render(
      <QueryClientProvider client={queryClient}>
        <RouterProvider router={router} />
      </QueryClientProvider>
    )
    expect(await screen.findByRole("option", { name: "Kurum varsayılanı · Uygula" })).toBeInTheDocument()
  })

  it("sunucu hatası anahtarın altında", async () => {
    renderField(
      [],
      { profile: "", semantic: false },
      "Kurum tabanı bu asistanda anlamsal denetim istiyor; anahtar kapatılamaz."
    )
    expect(await screen.findByText(/anahtar kapatılamaz/)).toBeInTheDocument()
  })
})
