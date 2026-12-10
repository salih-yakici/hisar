/** Etkinlik (KYR): "Yönlendirildi" toplam kutusu ve tablo sütunu; izle kipindeki yönlendirme "Uygulansaydı"da. */
import { screen, within } from "@testing-library/react"
import { afterEach, describe, expect, it, vi } from "vitest"

import { me, renderRoute, stubApi } from "@/test/app-router"
import { floor, profile, status } from "../test-fixtures"

const OWNER = me(["platform.guardrails.view", "platform.guardrails.manage"])
const row = (outcome: string, count: number) => ({
  day: "2026-12-09",
  profile_id: "p-default",
  rule_kind: "topic",
  rule: "t-unvan",
  side: "input",
  source: "chat",
  outcome,
  count,
})

afterEach(() => vi.unstubAllGlobals())

describe("Etkinlik › Yönlendirildi (KYR)", () => {
  it("yönlendirilen ayrı kutuda; izle kipindeki Uygulansaydı'da", async () => {
    stubApi({
      "/guardrails/profiles": [profile()],
      "/guardrails/floor": floor(),
      "/guardrails/status": status(),
      "/guardrails/activity": { days: 7, rows: [row("redirected", 3), row("would_redirect", 2)] },
    })
    await renderRoute("/guardrails?tab=activity", OWNER)
    await screen.findByRole("table", { name: "Profil ve kurala göre" })
    // Toplam kutusu: dt etiketi, kardeş dd sayı
    const box = (label: string) =>
      screen.getAllByText(label).find((el) => el.tagName === "DT")?.nextElementSibling?.textContent
    expect(box("Yönlendirildi")).toBe("3")
    expect(box("Uygulansaydı (izle kipi)")).toBe("2")
    const table = screen.getByRole("table", { name: "Profil ve kurala göre" })
    expect(within(table).getByRole("columnheader", { name: "Yönlendirildi" })).toBeInTheDocument()
    expect(screen.queryByText("Koruma kapalıyken sayım yapılmaz.")).toBeNull()
  })
})
