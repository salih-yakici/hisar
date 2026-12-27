import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { describe, expect, it, vi } from "vitest"

import { setLanguage } from "@/lib/i18n"
import { setToolLabels } from "@/lib/tool-labels"
import { TOOL_LABELS } from "@/lib/tool-labels.fixture"
import { ActionApproval } from "./action-approval"
import { pendingAction } from "@/test/fixtures/chat"

const action = pendingAction({
  id: "a1",
  connection: "Atlassian Cloud",
  tool: "createJiraIssue",
  arguments: { projectKey: "SCRUM", summary: "Hisar deneme" },
  expires_at: new Date(Date.now() + 10 * 60_000).toISOString(),
})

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

  it("düzenle: alanlar değiştirilip onaylanır; not düş: işlem yapılmadan not gider (OT O4)", async () => {
    const onDecide = vi.fn()
    render(<ActionApproval action={{ ...action, arguments: { ...action.arguments, gun: 3 } }} onDecide={onDecide} />)
    await userEvent.click(screen.getByRole("button", { name: "Düzenle" }))
    const summary = screen.getByLabelText("summary")
    await userEvent.clear(summary)
    await userEvent.type(summary, "Düzeltilmiş")
    const gun = screen.getByLabelText("gun")
    await userEvent.clear(gun)
    await userEvent.type(gun, "5")
    await userEvent.click(screen.getByRole("button", { name: "Düzenleyip onayla" }))
    expect(onDecide).toHaveBeenLastCalledWith("edit", {
      args: { projectKey: "SCRUM", summary: "Düzeltilmiş", gun: 5 },
    })
    await userEvent.click(screen.getByRole("button", { name: "Geri" }))
    await userEvent.click(screen.getByRole("button", { name: "Not düş" }))
    await userEvent.type(screen.getByLabelText("Asistana not (işlem yapılmaz)"), "Önce tarih ekle")
    await userEvent.click(screen.getByRole("button", { name: "Notu gönder" }))
    expect(onDecide).toHaveBeenLastCalledWith("respond", { message: "Önce tarih ekle" })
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

  describe("önceki deneme zaman aşımına uğradıysa (CY2)", () => {
    const TITLE = "Bu işlem daha önce yapılmış olabilir."
    const unknown = { ...action, outcome_unknown_before: true }

    it("açık kartta uyarır: hangi sistemde bakılacağı; ikinci onaylayanın salt okunur kartında da", () => {
      const { rerender } = render(<ActionApproval action={unknown} onDecide={vi.fn()} />)
      const card = screen.getByRole("group", { name: "Onayın gerekiyor" })
      expect(card).toHaveTextContent(
        `createJiraIssue${TITLE} Önceki deneme zaman aşımına uğradı, sistemden cevap gelmedi. Onaylamadan önce Atlassian Cloud sisteminde kontrol et.`
      )
      expect(screen.getByRole("button", { name: "Onayla" })).toBeEnabled()
      rerender(<ActionApproval action={unknown} />)
      expect(screen.getByText(TITLE)).toBeInTheDocument()
    })

    it("işaret yoksa, karar verildiyse ya da süre dolduysa uyarı yok", () => {
      const { rerender } = render(<ActionApproval action={action} onDecide={vi.fn()} />)
      expect(screen.queryByText(TITLE)).not.toBeInTheDocument()
      for (const decided of ["approved", "deciding-approve", "rejected"] as const) {
        rerender(<ActionApproval action={unknown} decided={decided} onDecide={vi.fn()} />)
        expect(screen.queryByText(TITLE)).not.toBeInTheDocument()
      }
      const past = new Date(Date.now() - 1000).toISOString()
      rerender(<ActionApproval action={{ ...unknown, expires_at: past }} onDecide={vi.fn()} />)
      expect(screen.queryByText(TITLE)).not.toBeInTheDocument()
    })
  })

  it("alt asistanın önerisi zinciriyle gösterilir (ADR-054)", () => {
    render(<ActionApproval action={{ ...action, via: ["proje", "jira-yazici"] }} onDecide={vi.fn()} />)
    expect(screen.getByRole("group", { name: "Onayın gerekiyor" })).toHaveTextContent(
      "Alt asistan proje › jira-yazici bunu yapmak istiyor"
    )
  })

  it("okunur başlık, biçimli açıklama, etiketli alan; teknik alan katlanır; İngilizcede çevrilir", async () => {
    setToolLabels(TOOL_LABELS)
    const jira = pendingAction({
      ...action,
      catalog: "atlassian-cloud",
      arguments: {
        cloudId: "c-123",
        projectKey: "SCRUM",
        summary: "CVE-2024-21762 acil yama",
        description: "## Etki\n- **ANK-FW01** açık",
        additional_fields: { priority: { name: "Highest" } },
      },
    })
    const { unmount } = render(<ActionApproval action={jira} onDecide={vi.fn()} />)
    const card = screen.getByRole("group", { name: "Onayın gerekiyor" })
    expect(card).toHaveTextContent("Jira'da kayıt açma")
    expect(screen.getByText("CVE-2024-21762 acil yama")).toHaveAttribute("title", "Başlık")
    expect(screen.getByRole("heading", { name: "Etki" })).toBeInTheDocument() // açıklama biçimli
    expect(screen.getByText("ANK-FW01").tagName).toBe("SPAN") // kalın, yıldızsız
    expect(screen.getByText("Proje")).toHaveAttribute("title", "projectKey")
    expect(screen.getByText("Öncelik").nextSibling).toHaveTextContent("Highest") // iç içe alan düz satır
    expect(screen.getByText("Teknik ayrıntılar").closest("details")?.open).toBe(false)
    unmount()
    await setLanguage("en")
    try {
      render(<ActionApproval action={jira} onDecide={vi.fn()} />)
      // Katalogda İngilizcesi yoksa Türkçesi
      expect(screen.getByRole("group", { name: "Your approval is needed" })).toHaveTextContent("Jira'da kayıt açma")
      expect(screen.getByText("Project")).toBeInTheDocument()
      expect(screen.getByText("Technical details")).toBeInTheDocument()
    } finally {
      await setLanguage("tr")
      setToolLabels(null)
    }
  })

  it("plan onayı kartı (PY K1): plan kartı yeni alanlarla, zorunlu adım uyarısı, onay kararı", async () => {
    const onDecide = vi.fn()
    const todos = [
      { content: "Bülteni oku", status: "pending", id: "s1", skill: "general", required: true },
      { content: "Rapor yaz", status: "pending", id: "s2", skill: "rapor" },
    ]
    const plan = {
      ...action,
      connection: "Hisar",
      tool: "write_todos",
      arguments: { todos, assumptions: ["Son 30 gün"] },
    }
    render(<ActionApproval action={plan} onDecide={onDecide} />)
    const card = screen.getByRole("region", { name: "Plan" })
    expect(card).toHaveTextContent("Bülteni okuZorunlu")
    expect(card).toHaveTextContent("Son 30 gün")
    expect(screen.getByText(/Zorunlu adımlar plandan çıkarılamaz/)).toBeInTheDocument()
    await userEvent.click(screen.getByRole("button", { name: "Onayla" }))
    expect(onDecide).toHaveBeenCalledWith("approve")
  })
})
