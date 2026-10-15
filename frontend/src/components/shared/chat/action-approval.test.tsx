import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { describe, expect, it, vi } from "vitest"

import { ActionApproval } from "./action-approval"

const action = {
  id: "a1",
  connection: "Atlassian Cloud",
  tool: "createJiraIssue",
  arguments: { projectKey: "SCRUM", summary: "Hisar deneme" },
  expires_at: new Date(Date.now() + 10 * 60_000).toISOString(),
}

describe("ActionApproval (ADR-040)", () => {
  it("işlemi alanlarıyla gösterir, karar düğmeleri çağırır", async () => {
    const onDecide = vi.fn()
    render(<ActionApproval action={action} onDecide={onDecide} />)
    const card = screen.getByRole("group", { name: "Onayın gerekiyor" })
    expect(card).toHaveTextContent("Atlassian Cloud › createJiraIssue")
    expect(card).toHaveTextContent("Hisar deneme")
    expect(card).toHaveTextContent("10 dk içinde onaylanmazsa geçersiz olur")
    await userEvent.click(screen.getByRole("button", { name: "Onayla" }))
    await userEvent.click(screen.getByRole("button", { name: "Vazgeç" }))
    expect(onDecide.mock.calls).toEqual([["approve"], ["reject"]])
  })

  it("karar verilmiş ya da süresi dolmuş kart kilitlidir", () => {
    const { rerender } = render(<ActionApproval action={action} decided="approved" onDecide={vi.fn()} />)
    expect(screen.queryByRole("button", { name: "Onayla" })).not.toBeInTheDocument()
    expect(screen.getByText("Onaylandı ve çalıştırıldı.")).toBeInTheDocument()
    rerender(
      <ActionApproval
        action={{ ...action, expires_at: new Date(Date.now() - 1000).toISOString() }}
        onDecide={vi.fn()}
      />
    )
    expect(screen.queryByRole("button", { name: "Onayla" })).not.toBeInTheDocument()
    expect(screen.getByText("Onay süresi doldu; hiçbir şey yazılmadı.")).toBeInTheDocument()
  })

  it("alt asistanın önerisi zinciriyle gösterilir (ADR-054)", () => {
    render(<ActionApproval action={{ ...action, via: ["proje", "jira-yazici"] }} onDecide={vi.fn()} />)
    expect(screen.getByRole("group", { name: "Onayın gerekiyor" })).toHaveTextContent(
      "Alt asistan proje › jira-yazici bunu yapmak istiyor"
    )
  })
})
