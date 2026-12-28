import { render, screen } from "@testing-library/react"
import { describe, expect, it, vi } from "vitest"

import { DiffView } from "@/features/assistants/components/lifecycle/diff-view"
import type { DefinitionDiff } from "@/features/assistants/lifecycle"

const done = { isPending: false, isError: false, isSuccess: true, data: [] }
vi.mock("@/features/assistants/hooks/use-assistants", () => ({
  useSkills: () => done,
  useMcpConnections: () => done,
}))
vi.mock("@/lib/collections/hooks", () => ({ useCollectionChoices: () => done }))
vi.mock("@/lib/models/hooks", () => ({ useModelLabel: () => (v: string) => v }))

const none = { added: [], removed: [] }

describe("fark görünümü › arama kipi (RM)", () => {
  it("kip değişikliği okunur adlarla satır olur", () => {
    const diff: DefinitionDiff = {
      prompt: null,
      tools: none,
      skills: none,
      mcp: none,
      write: none,
      auto: none,
      delegates: none,
      workflow: none,
      collections: none,
      settings: [{ field: "retrieval_mode", from: "routed", to: "always" }],
      content: [],
      sampling: [],
      reasoning: null,
      empty: false,
    }
    render(<DiffView diff={diff} />)
    expect(screen.getByText(/Arama kipi/).closest("p")).toHaveTextContent(
      "Arama kipi: Gerektiğinde ara → Her soruda ara"
    )
  })
})

describe("fark görünümü › özetten sonra kalan kısım (BGD)", () => {
  it('boş değer "Kurum ayarı" olarak okunur', () => {
    const diff: DefinitionDiff = {
      prompt: null,
      tools: none,
      skills: none,
      mcp: none,
      write: none,
      auto: none,
      delegates: none,
      workflow: none,
      collections: none,
      settings: [{ field: "context_keep_pct", from: "", to: "30" }],
      content: [],
      sampling: [],
      reasoning: null,
      empty: false,
    }
    render(<DiffView diff={diff} />)
    expect(screen.getByText(/Özetten sonra/).closest("p")).toHaveTextContent(
      "Özetten sonra aynen kalan kısım (%): Kurum ayarı → 30"
    )
  })
})

describe("fark görünümü › gelişmiş ayarlar (MAY)", () => {
  it('"top_k 20 → 40" biçiminde; boş değer "Önerilen"', () => {
    const diff: DefinitionDiff = {
      prompt: null,
      tools: none,
      skills: none,
      mcp: none,
      write: none,
      auto: none,
      delegates: none,
      workflow: none,
      collections: none,
      settings: [],
      content: [],
      sampling: [
        { name: "top_k", from: 20, to: 40 },
        { name: "top_p", from: null, to: 0.8 },
      ],
      reasoning: null,
      empty: false,
    }
    render(<DiffView diff={diff} />)
    expect(screen.getByText("top_k").closest("p")).toHaveTextContent("Gelişmiş · top_k: 20 → 40")
    expect(screen.getByText("top_p").closest("p")).toHaveTextContent("Gelişmiş · top_p: Önerilen → 0,8")
  })
})

describe("fark görünümü › düşünme (RE)", () => {
  it('tek satır "Düşünme: … → …"; boş değer "Model varsayılanı"', () => {
    const diff: DefinitionDiff = {
      prompt: null,
      tools: none,
      skills: none,
      mcp: none,
      write: none,
      auto: none,
      delegates: none,
      workflow: none,
      collections: none,
      settings: [],
      content: [],
      sampling: [],
      reasoning: { from: null, to: "xhigh" },
      empty: false,
    }
    render(<DiffView diff={diff} />)
    expect(screen.getByText("Düşünme: Model varsayılanı → Çok yüksek")).toBeInTheDocument()
  })
})
