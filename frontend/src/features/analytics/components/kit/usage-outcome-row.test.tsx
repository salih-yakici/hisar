import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { describe, expect, it, vi } from "vitest"

import { UsageOutcomeRow } from "./usage-outcome-row"

const common = {
  channel: null,
  channelTake: null,
  channelLabel: (k: string) => k,
  events: [],
  outcomeFootnote: "dipnot",
}

describe("kurum ve asistan görünümünün ortak gövdesi", () => {
  it("kurum ve asistan verisiyle aynı sonuç halkasını çizer; dilim seçimi detaya gider", async () => {
    const onOutcome = vi.fn()
    const counts = { runs: 10, answered: 7, notFound: 2, errors: 1 }
    const { unmount } = render(<UsageOutcomeRow idPrefix="ov" outcome={counts} onOutcome={onOutcome} {...common} />)
    const tenantText = screen.getByText(/Her 100 sorudan 70/).textContent
    unmount()
    render(<UsageOutcomeRow idPrefix="as" outcome={{ ...counts }} onOutcome={onOutcome} {...common} />)
    expect(screen.getByText(/Her 100 sorudan 70/).textContent).toBe(tenantText)
    await userEvent.click(screen.getByRole("button", { name: /Kaynak bulunamadı/ }))
    expect(onOutcome).toHaveBeenCalledWith("not_found")
  })

  it("çağrı yoksa iki kart da boş durumla", () => {
    render(<UsageOutcomeRow idPrefix="as" outcome={null} onOutcome={vi.fn()} {...common} />)
    expect(screen.getAllByText("Bu dönemde asistan çağrısı yok.")).toHaveLength(2)
  })
})
