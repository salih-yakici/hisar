import { describe, expect, it } from "vitest"

import type { Template } from "./types"
import { definitionOf, fromAssistant, fromTemplate } from "./wizard-values"

const template = (definition: Record<string, unknown>) =>
  ({ slug: "ik", definition: { model: "strong", system_prompt: "x", tools: [], ...definition } }) as unknown as Template

describe("sihirbaz değerleri › arama kipi (RM)", () => {
  it("şablonda kip yoksa varsayılan, varsa şablonun kipi", () => {
    expect(fromTemplate(template({})).retrieval_mode).toBe("always")
    expect(fromTemplate(template({ retrieval_mode: "routed" })).retrieval_mode).toBe("routed")
  })

  it("doküman araması seçiliyken kip tanıma gider; değilse varsayılan gider", () => {
    const values = fromAssistant({
      name: "İK",
      collection_ids: [],
      definition: { ...template({ retrieval_mode: "auto", tools: ["search_documents"] }).definition },
    } as never)
    expect(definitionOf(values).retrieval_mode).toBe("auto")
    expect(definitionOf({ ...values, tools: ["calculate"] }).retrieval_mode).toBe("always")
  })
})
