import { describe, expect, it } from "vitest"

import { editorSchema, forkSchema, wizardSchemaFor } from "./schemas"

describe("asistan formları", () => {
  it("ad zorunlu ve kırpılır", () => {
    expect(forkSchema.safeParse({ name: "  ", collection_ids: [] }).success).toBe(false)
    expect(forkSchema.parse({ name: " İK ", collection_ids: [] }).name).toBe("İK")
  })

  it("boş açıklama null olur, talimat zorunlu", () => {
    const base = { name: "x", description: " ", model: "strong", system_prompt: "t", tools: [], collection_ids: [] }
    expect(editorSchema.parse(base).description).toBeNull()
    expect(editorSchema.safeParse({ ...base, system_prompt: "" }).success).toBe(false)
    expect(editorSchema.safeParse({ ...base, model: "" }).success).toBe(false) // izinli roller sunucuda (H18)
  })
})

describe("adım adım form", () => {
  it("her alan bir adıma ait; ad zorunlu, şablon değil (boş asistan)", async () => {
    const { WIZARD_STEPS, wizardSchema } = await import("./schemas")
    const all = WIZARD_STEPS.flatMap((s) => s.fields as readonly string[])
    expect(new Set(all)).toEqual(new Set(Object.keys(wizardSchema.shape)))
    const r = wizardSchema.safeParse({
      template_slug: "",
      name: " ",
      description: "",
      allowed_groups: "",
      collection_ids: [],
      tools: [],
      skills: [],
      model: "strong",
      temperature: 0.2,
      max_tool_calls: 8,
      output_format: "markdown",
      system_prompt: "x",
      mcp: [],
      mcp_write: false,
      code_exec: false,
      code_network: false,
      planning: false,
      subtasks: false,
      user_memory: false,
      assistant_memory: false,
      plan_approval: false,
      task_memory: false,
      browser: false,
      browser_read_only: false,
      voice: {
        enabled: false,
        voice: "varsayilan",
        greeting: "",
        interruptions: true,
        silence_s: 20,
        max_minutes: 10,
        handoff: "",
        filler: true,
        filler_after_s: 2,
        silence_check: true,
        checklist: "",
      },
      api_write: "off",
      api_auto_tools: [],
      delegates: [],
      stream: true,
    })
    expect(r.success).toBe(false)
    expect(r.error?.issues.map((i) => i.path[0])).toEqual(["name"])
  })
})

describe("wizardSchemaFor", () => {
  it("talimat sınırı kurumun değerinden gelir", () => {
    const prompt = "x".repeat(9000)
    expect(wizardSchemaFor(20000).shape.system_prompt.safeParse(prompt).success).toBe(true)
    expect(wizardSchemaFor(8000).shape.system_prompt.safeParse(prompt).success).toBe(false)
  })
})

describe("kimler kullanabilir (AY)", () => {
  it("virgüllü grupları koleksiyon kuralıyla denetler", () => {
    const field = wizardSchemaFor(20000).shape.allowed_groups
    expect(field.safeParse("").success).toBe(true) // boş = herkes
    expect(field.safeParse("finans, ik").success).toBe(true)
    expect(field.safeParse("Finans Ekibi").success).toBe(false)
  })
})

describe("ses kanalı kontrol listesi", () => {
  it("satır başına bir madde; boş satır atlanır; en çok 10, madde en çok 200 karakter", async () => {
    const { checklistItems, wizardSchema } = await import("./schemas")
    expect(checklistItems(" Ad soruldu mu? \n\n  Yasak ifade? ")).toEqual(["Ad soruldu mu?", "Yasak ifade?"])
    const voice = wizardSchema.shape.voice
    const base = {
      enabled: true,
      voice: "varsayilan",
      greeting: "",
      interruptions: true,
      silence_s: 20,
      max_minutes: 10,
      handoff: "",
      filler: true,
      filler_after_s: 2,
      silence_check: true,
    }
    expect(voice.safeParse({ ...base, checklist: "a\nb" }).success).toBe(true)
    expect(voice.safeParse({ ...base, checklist: Array(11).fill("m").join("\n") }).success).toBe(false)
    expect(voice.safeParse({ ...base, checklist: "x".repeat(201) }).success).toBe(false)
  })
})
