import { describe, expect, it } from "vitest"

import { editorSchema, forkSchema } from "./schemas"

describe("asistan formları", () => {
  it("ad zorunlu ve kırpılır", () => {
    expect(forkSchema.safeParse({ name: "  ", collection_ids: [] }).success).toBe(false)
    expect(forkSchema.parse({ name: " İK ", collection_ids: [] }).name).toBe("İK")
  })

  it("boş açıklama null olur, talimat zorunlu", () => {
    const base = { name: "x", description: " ", model: "strong", system_prompt: "t", tools: [], collection_ids: [] }
    expect(editorSchema.parse(base).description).toBeNull()
    expect(editorSchema.safeParse({ ...base, system_prompt: "" }).success).toBe(false)
    expect(editorSchema.safeParse({ ...base, model: "gpt-4" }).success).toBe(false)
  })
})
