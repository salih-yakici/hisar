import { render, screen } from "@testing-library/react"
import { describe, expect, it, vi } from "vitest"

import { DiffView } from "@/features/assistants/components/lifecycle/diff-view"
import type { DefinitionDiff } from "@/features/assistants/lifecycle"

const done = { isPending: false, isError: false, isSuccess: true, data: [] }
vi.mock("@/features/assistants/hooks/use-assistants", () => ({
  useSkills: () => done,
  useMcpConnections: () => done,
  useCollectionChoices: () => done,
}))
vi.mock("@/lib/models/hooks", () => ({ useModelLabel: () => (v: string) => v }))

const none = { added: [], removed: [] }

describe("fark görünümü › arama kipi (RM)", () => {
  it("kip değişikliği okunur adlarla satır olur", () => {
    const diff: DefinitionDiff = {
      prompt: null,
      tools: none,
      skills: none,
      mcp: none,
      auto: none,
      delegates: none,
      collections: none,
      settings: [{ field: "retrieval_mode", from: "routed", to: "always" }],
      empty: false,
    }
    render(<DiffView diff={diff} />)
    expect(screen.getByText(/Arama kipi/).closest("p")).toHaveTextContent(
      "Arama kipi: Gerektiğinde ara → Her soruda ara"
    )
  })
})
