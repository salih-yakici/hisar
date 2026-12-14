import { useEffect, useState } from "react"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { createMemoryHistory, createRootRoute, createRouter, RouterProvider } from "@tanstack/react-router"
import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, describe, expect, it, vi } from "vitest"

import { stubApi } from "@/test/app-router"
import { RULES, profile, status } from "../test-fixtures"
import type { GuardStatus } from "../types"
import { GuardProfileField } from "./guard-profile-field"

const PROFILES = [
  profile({ id: "p1", name: "Genel" }),
  profile({ id: "p2", name: "Müşteri hizmetleri", is_default: false, policy: { mode: "monitor", rules: RULES } }),
]

const seen: { profile?: string; semantic?: boolean; enabled?: boolean } = {}

function Harness({
  initial,
  semanticError,
}: {
  initial: { profile: string; semantic: boolean; enabled?: boolean }
  semanticError?: string
}) {
  const [profile, setProfile] = useState(initial.profile)
  const [semantic, setSemantic] = useState(initial.semantic)
  const [enabled, setEnabled] = useState(initial.enabled ?? true)
  useEffect(() => {
    seen.profile = profile
    seen.semantic = semantic
    seen.enabled = enabled
  }, [profile, semantic, enabled])
  return (
    <GuardProfileField
      profile={profile}
      onProfile={setProfile}
      enabled={enabled}
      // Formun işi (step-behavior): kapatınca profil boşalır
      onEnabled={(on) => {
        setEnabled(on)
        if (!on) setProfile("")
      }}
      semantic={semantic}
      onSemantic={setSemantic}
      onSemanticSync={setSemantic}
      semanticError={semanticError}
    />
  )
}

function renderField(
  floor: GuardStatus["floor_semantic"] = [],
  initial: { profile: string; semantic: boolean; enabled?: boolean } = { profile: "", semantic: true },
  err?: string,
  over: Partial<GuardStatus> = {}
) {
  stubApi({ "/guardrails/profiles": PROFILES, "/guardrails/status": { ...status({}, floor), ...over } })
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

describe("asistan › Koruma kapalı (KYR)", () => {
  it("seçilince profil boşalır, açıklama görünür; anlamsal anahtar ve düzenle bağlantısı gizlenir", async () => {
    const user = renderField([], { profile: "p2", semantic: true })
    const select = await screen.findByRole("combobox", { name: "Koruma profili" })
    await user.selectOptions(select, screen.getByRole("option", { name: "Koruma kapalı" }))
    expect(seen.enabled).toBe(false)
    expect(seen.profile).toBe("")
    expect(select).toHaveValue("off")
    expect(screen.getByText("Bu asistanda profil kuralları uygulanmaz. Kurum tabanı yine uygulanır.")).toBeVisible()
    expect(screen.queryByRole("switch", { name: /Anlamsal denetim/ })).toBeNull()
    expect(screen.queryByRole("link", { name: /Koruma sayfasında düzenle/ })).toBeNull()
  })

  it("kapalıdan profil seçimine dönünce koruma açılır ve profil yazılır", async () => {
    const user = renderField([], { profile: "", semantic: true, enabled: false })
    const select = await screen.findByRole("combobox", { name: "Koruma profili" })
    expect(select).toHaveValue("off")
    await user.selectOptions(select, "p2")
    expect(seen.enabled).toBe(true)
    expect(seen.profile).toBe("p2")
    expect(screen.getByRole("switch", { name: /Anlamsal denetim/ })).toBeInTheDocument()
  })

  it("kurum anahtarı kapalıyken seçimin etkisiz olduğu yazılır", async () => {
    renderField([], { profile: "", semantic: true }, undefined, { protection_off: true })
    expect(
      await screen.findByText("Koruma kurum genelinde kapalı; bu asistanın seçimi şu an etkisiz.")
    ).toBeInTheDocument()
  })

  it("kurum anahtarı açıkken uyarı yok", async () => {
    renderField([], { profile: "", semantic: true }, undefined, { protection_off: false })
    await screen.findByRole("combobox", { name: "Koruma profili" })
    expect(screen.queryByText(/Koruma kurum genelinde kapalı/)).toBeNull()
  })
})
