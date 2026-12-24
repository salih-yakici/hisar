/** Görev ayarları › Koruma sınırları: plan kısıtları okunur adıyla (PY); dört durumun yükleniyor, hata ve dolu hâli. */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { render, screen, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, describe, expect, it, vi } from "vitest"

import { TaskLimits } from "@/features/tasks/components/task-limits"
import { apiError, stubApi } from "@/test/app-router"

const row = (key: string, value: number, min: number) => ({
  key,
  value,
  default: value,
  min,
  max: 64,
  group: "guard",
  editable: true,
  set_by: null,
})

function renderLimits(reply: unknown) {
  stubApi({ "/tasks/limits": reply })
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <QueryClientProvider client={client}>
      <TaskLimits />
    </QueryClientProvider>
  )
  return userEvent.setup()
}

afterEach(() => vi.unstubAllGlobals())

describe("görev ayarları › plan kısıtları (PY)", () => {
  it("koruma sınırlarında dört plan kısıtı okunur adıyla, düzenlenebilir", async () => {
    const user = renderLimits({
      autonomous_tasks: 0,
      limits: [
        row("plan_steps_per_run", 8, 1),
        row("plan_timeout_s", 600, 1),
        row("plan_token_budget", 200000, 1),
        row("plan_escalate_after_calls", 3, 0),
      ],
    })
    await user.click(screen.getByText("Görev ayarları"))
    const guard = await screen.findByRole("region", { name: "Koruma sınırları" })
    for (const name of [
      "Koşu başına plan adımı (yeniden plan dahil)",
      "Planın en uzun süresi (sn)",
      "Planın jeton bütçesi",
      "Plansız işte plana geçmeden önceki araç çağrısı (0 = kapalı)",
    ])
      expect(within(guard).getByRole("spinbutton", { name })).toBeInTheDocument()
    expect(within(guard).queryByText("plan_steps_per_run")).toBeNull()
  })

  it("hata: Türkçe mesaj ve tekrar dene", async () => {
    const user = renderLimits(apiError(403, "forbidden"))
    await user.click(screen.getByText("Görev ayarları"))
    expect(await screen.findByText(/Bu işlem için yetkin yok/)).toBeInTheDocument()
    expect(screen.getByRole("button", { name: "Tekrar dene" })).toBeInTheDocument()
  })
})
