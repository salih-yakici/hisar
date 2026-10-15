import { render, screen, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { describe, expect, it, vi } from "vitest"

import { healthState } from "../health"
import type { NamedUsage, UsageDay } from "../types"
import { EntityExplorer } from "./entity-explorer"

const m = (requests: number) => ({
  requests,
  failed: 0,
  prompt_tokens: requests * 10,
  completion_tokens: requests,
  tokens: requests * 11,
  spend: 0,
})
const named = (name: string, requests: number, ref?: string): NamedUsage => ({
  name,
  kind: "",
  metrics: m(requests),
  ref,
})
const DAILY: UsageDay[] = [
  { day: "2026-10-08", metrics: m(5), by_model: { "hisar-a": 5 }, by_key: { crm: 2 } },
  { day: "2026-10-09", metrics: m(3), by_model: { "hisar-a": 3 }, by_key: { crm: 1 } },
]

describe("Kırılım gezgini", () => {
  it("ilk 6'yı gösterir, devamını açar; asistan satırı asistan görünümüne geçer", async () => {
    const onAssistant = vi.fn()
    const assistants = Array.from({ length: 8 }, (_, i) => named(`Asistan ${i + 1}`, 100 - i, `a-${i + 1}`))
    render(
      <EntityExplorer
        assistants={assistants}
        keys={[named("crm", 3)]}
        models={[named("hisar-a", 8)]}
        daily={DAILY}
        tab="asistanlar"
        onTab={() => {}}
        onAssistant={onAssistant}
      />
    )
    expect(screen.queryByText("Asistan 7")).not.toBeInTheDocument()
    await userEvent.click(screen.getByRole("button", { name: "Tümünü göster (8)" }))
    expect(screen.getByText("Asistan 8")).toBeInTheDocument()
    await userEvent.click(screen.getByRole("button", { name: /Asistan 2/ }))
    expect(onAssistant).toHaveBeenCalledWith("a-2")
  })

  it("anahtar satırı sekme içinde ayrıntı açar", async () => {
    render(
      <EntityExplorer
        assistants={[]}
        keys={[named("crm", 3)]}
        models={[]}
        daily={DAILY}
        tab="anahtarlar"
        onTab={() => {}}
        onAssistant={() => {}}
      />
    )
    await userEvent.click(screen.getByRole("button", { name: /crm/ }))
    const detail = screen.getByRole("button", { name: "Ayrıntıyı kapat" }).closest("div")!.parentElement!
    expect(within(detail).getByText(/2 gün etkin/)).toBeInTheDocument()
  })
})

describe("sağlık hücresi", () => {
  it("çağrı yok / sorunsuz / bulamadım / hata (önce hata)", () => {
    expect(healthState(0, 0, 0)).toBe("idle")
    expect(healthState(10, 0, 1)).toBe("ok")
    expect(healthState(10, 0, 5)).toBe("not_found")
    expect(healthState(10, 1, 5)).toBe("errors")
    expect(healthState(2, 2, 0, 3)).toBe("ok") // az çağrıda oran yok
  })
})
