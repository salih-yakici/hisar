import { createMemoryHistory, createRootRoute, createRouter, RouterProvider } from "@tanstack/react-router"
import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, describe, expect, it } from "vitest"

import type { OnboardingData } from "../steps"
import { OnboardingCard } from "./onboarding-card"

/** Link için en küçük yönlendirici. */
function renderCard(data: OnboardingData, tenantId = "t1") {
  const rootRoute = createRootRoute({
    component: () => (
      <main>
        <OnboardingCard tenantId={tenantId} data={data} />
      </main>
    ),
  })
  const router = createRouter({ routeTree: rootRoute, history: createMemoryHistory({ initialEntries: ["/"] }) })
  return render(<RouterProvider router={router} />)
}

afterEach(() => localStorage.clear())

describe("OnboardingCard", () => {
  it("anahtar yokken 1. adımın eylemi oluşturma diyaloğuna götürür; 2-3 yakında", async () => {
    renderCard({ keyCount: 0 })
    const link = await screen.findByRole("link", { name: "Anahtar oluştur" })
    expect(link).toHaveAttribute("href", "/anahtarlar?olustur=true")
    expect(screen.getAllByText("Yakında")).toHaveLength(2) // collectionCount verilmedi
    expect(screen.getByText(/0\/3 tamamlandı/)).toBeInTheDocument()
  })

  it("anahtar varsa 1. adım tamamlandı olarak okunur", async () => {
    renderCard({ keyCount: 1 })
    expect(await screen.findByText(/1\/3 tamamlandı/)).toBeInTheDocument()
    expect(screen.getByText("(tamamlandı)", { exact: false })).toBeInTheDocument()
    expect(screen.queryByRole("link", { name: "Anahtar oluştur" })).toBeNull()
  })

  it("gizlenince kaybolur ve aynı kiracı için gizli kalır; başka kiracıyı etkilemez", async () => {
    const user = userEvent.setup()
    const first = renderCard({ keyCount: 0 }, "t1")
    await user.click(await screen.findByRole("button", { name: "Kılavuzu gizle" }))
    expect(screen.queryByText("Başlarken")).toBeNull()
    first.unmount()

    const again = renderCard({ keyCount: 0 }, "t1")
    await screen.findByRole("main") // yönlendirici çizdi
    expect(screen.queryByText("Başlarken")).toBeNull()
    again.unmount()

    renderCard({ keyCount: 0 }, "t2")
    expect(await screen.findByText("Başlarken")).toBeInTheDocument()
  })
})

describe("OnboardingCard 1.3", () => {
  it("koleksiyon verisi gelince 2. adım çalışır; eylemi oluşturmaya götürür", async () => {
    renderCard({ keyCount: 1, collectionCount: 0 })
    const link = await screen.findByRole("link", { name: "Koleksiyon oluştur" })
    expect(link).toHaveAttribute("href", "/koleksiyonlar?olustur=true")
    expect(screen.getAllByText("Yakında")).toHaveLength(1)
  })

  it("hazır dokümanlı koleksiyon varsa 2/3", async () => {
    renderCard({ keyCount: 1, collectionCount: 1 })
    expect(await screen.findByText(/2\/3 tamamlandı/)).toBeInTheDocument()
  })
})
