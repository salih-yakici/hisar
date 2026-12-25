/** Sihirbazın sağ özeti (ATA Kabul 4): Seçilen araçlar (bağlı sistemler yazma izniyle, ARC) hep; Skill'ler ve Alt
 * asistanlar yalnızca doluysa; sesli görüşme satırı yok (TL maket onayı). */
import { render, screen } from "@testing-library/react"
import { describe, expect, it, vi } from "vitest"

import { Summary } from "@/features/assistants/components/wizard/step-try"
import type { WizardValues } from "@/features/assistants/schemas"
import { VOICE_OFF, newAssistantValues } from "@/features/assistants/wizard-values"

const done = (data: unknown[]) => ({ isPending: false, isError: false, isSuccess: true, data })
vi.mock("@/features/assistants/hooks/use-assistants", () => ({
  useSkills: () => done([{ slug: "maddeler", name: "Madde madde özet" }]),
  useMcpConnections: () =>
    done([
      { slug: "jira", name: "Jira (BT Destek)", write_tools: ["kayit_ac"] },
      { slug: "erp", name: "ERP", write_tools: ["siparis_ac"] },
      { slug: "ik", name: "İK", write_tools: [] },
    ]),
  useAssistants: () => done([{ slug: "vpn", name: "Ağ ve VPN uzmanı" }]),
}))
vi.mock("@/lib/collections/hooks", () => ({
  useCollectionChoices: () => done([{ id: "c1", name: "BT prosedürleri" }]),
}))
vi.mock("@/lib/models/hooks", () => ({ useModelLabel: () => () => "Güçlü model" }))

const blank = (): WizardValues => ({ ...newAssistantValues(), name: "BT", tools: [], skills: [] })
const row = (label: string) => screen.queryByText(label, { selector: "span.text-xs" })?.parentElement ?? null

describe("sihirbaz › özet (ATA Kabul 4)", () => {
  it("araç yoksa ne demek olduğu yazılır; boş yetenek satırı yok", () => {
    render(<Summary values={blank()} templates={[]} />)
    expect(row("Seçilen araçlar (0)")).toHaveTextContent("Asistan yalnızca konuşur; araç kullanmaz.")
    for (const label of ["Skill'ler", "Alt asistanlar"]) expect(row(label)).toBeNull()
  })

  it("yalnızca belge araçları seçiliyse “yalnızca konuşur” denmez", () => {
    render(<Summary values={{ ...blank(), tools: ["search_documents"] }} templates={[]} />)
    expect(row("Seçilen araçlar (0)")).toHaveTextContent("Seçilmedi")
  })

  it("dolu satırlar ayrı; bağlantı ve alt asistan adıyla; belge araçları Bilgi tabanı altında; ses satırı yok", () => {
    const values: WizardValues = {
      ...blank(),
      collection_ids: ["c1"],
      tools: ["search_documents", "calculate", "web_search"],
      code_exec: true,
      skills: ["maddeler"],
      mcp: ["jira", "erp", "ik"],
      mcp_write: true,
      mcp_write_connections: ["jira"],
      delegates: [{ assistant: "vpn", when: "" }],
      subtasks: true,
      voice: { ...VOICE_OFF, enabled: true },
    }
    render(<Summary values={values} templates={[]} />)
    expect(row("Belgeleri kullanma")).toHaveTextContent("Dokümanlarda ara")
    const tools = row("Seçilen araçlar (6)")
    expect(tools).toHaveTextContent("Hesapla")
    expect(tools).toHaveTextContent("İnternette ara")
    expect(tools).toHaveTextContent("Kod çalıştırma")
    expect(tools).not.toHaveTextContent("Dokümanlarda ara")
    expect(row("Skill'ler")).toHaveTextContent("Madde madde özet")
    // Yazan işlemi olan sistemde izin yazılır (sistem başına); olmayanda yalnızca ad
    expect(tools).toHaveTextContent("Jira (BT Destek)Okur, onayla yazarERPYalnızca okurİKHesapla")
    expect(row("Alt asistanlar")).toHaveTextContent("Ağ ve VPN uzmanıİşi alt görevlere böler")
    expect(screen.queryByText(/Sesli görüşme|Ses kanalı/)).toBeNull()
  })

  it("yalnızca alt görev açıksa Alt asistanlar satırı görünür, “Seçilmedi” yok", () => {
    render(<Summary values={{ ...blank(), subtasks: true }} templates={[]} />)
    expect(row("Alt asistanlar")).toHaveTextContent("İşi alt görevlere böler")
  })
})
