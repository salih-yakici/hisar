/** Sihirbazın sağ özeti (ATA Kabul 4): Araçlar / Skill'ler / Bağlı sistemler (adıyla) / Alt asistanlar ayrı satırlar,
 * yalnızca dolu olanlar; hepsi boşsa tek "Yetenekler: Seçilmedi"; sesli görüşme satırı yok (TL maket onayı). */
import { render, screen } from "@testing-library/react"
import { describe, expect, it, vi } from "vitest"

import { Summary } from "@/features/assistants/components/wizard/step-try"
import type { WizardValues } from "@/features/assistants/schemas"
import { VOICE_OFF, newAssistantValues } from "@/features/assistants/wizard-values"

const done = (data: unknown[]) => ({ isPending: false, isError: false, isSuccess: true, data })
vi.mock("@/features/assistants/hooks/use-assistants", () => ({
  useSkills: () => done([{ slug: "maddeler", name: "Madde madde özet" }]),
  useMcpConnections: () => done([{ slug: "jira", name: "Jira (BT Destek)" }]),
  useAssistants: () => done([{ slug: "vpn", name: "Ağ ve VPN uzmanı" }]),
}))
vi.mock("@/lib/collections/hooks", () => ({
  useCollectionChoices: () => done([{ id: "c1", name: "BT prosedürleri" }]),
}))
vi.mock("@/lib/models/hooks", () => ({ useModelLabel: () => () => "Güçlü model" }))

const blank = (): WizardValues => ({ ...newAssistantValues(), name: "BT", tools: [], skills: [] })
const row = (label: string) => screen.queryByText(label, { selector: "span.text-xs" })?.parentElement ?? null

describe("sihirbaz › özet (ATA Kabul 4)", () => {
  it("hepsi boşsa tek “Yetenekler: Seçilmedi”; yetenek satırı yok", () => {
    render(<Summary values={blank()} templates={[]} />)
    expect(row("Yetenekler")).toHaveTextContent("Seçilmedi")
    for (const label of ["Araçlar", "Skill'ler", "Bağlı sistemler", "Alt asistanlar"]) expect(row(label)).toBeNull()
  })

  it("dolu satırlar ayrı; bağlantı ve alt asistan adıyla; belge araçları Bilgi tabanı altında; ses satırı yok", () => {
    const values: WizardValues = {
      ...blank(),
      collection_ids: ["c1"],
      tools: ["search_documents", "calculate", "web_search"],
      code_exec: true,
      skills: ["maddeler"],
      mcp: ["jira"],
      mcp_write: true,
      delegates: [{ assistant: "vpn", when: "" }],
      subtasks: true,
      voice: { ...VOICE_OFF, enabled: true },
    }
    render(<Summary values={values} templates={[]} />)
    expect(row("Belgeleri kullanma")).toHaveTextContent("Dokümanlarda ara")
    const tools = row("Araçlar")
    expect(tools).toHaveTextContent("Hesapla")
    expect(tools).toHaveTextContent("İnternette ara")
    expect(tools).toHaveTextContent("Kod çalıştırma")
    expect(tools).not.toHaveTextContent("Dokümanlarda ara")
    expect(row("Skill'ler")).toHaveTextContent("Madde madde özet")
    expect(row("Bağlı sistemler")).toHaveTextContent("Jira (BT Destek)Onaylı yazma")
    expect(row("Alt asistanlar")).toHaveTextContent("Ağ ve VPN uzmanıİşi alt görevlere böler")
    expect(row("Yetenekler")).toBeNull()
    expect(screen.queryByText(/Sesli görüşme|Ses kanalı/)).toBeNull()
  })

  it("yalnızca alt görev açıksa Alt asistanlar satırı görünür, “Seçilmedi” yok", () => {
    render(<Summary values={{ ...blank(), subtasks: true }} templates={[]} />)
    expect(row("Alt asistanlar")).toHaveTextContent("İşi alt görevlere böler")
    expect(row("Yetenekler")).toBeNull()
  })
})
