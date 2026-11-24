import { describe, expect, it } from "vitest"

import { TENANT_LIMITS_DEFAULT } from "@/lib/tenant-limits/defaults"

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
      retrieval_mode: "routed",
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

describe("arama kipi (RM)", () => {
  it("üç kip kabul edilir, değer kümesi dışı reddedilir; alan Yetenekler adımında", async () => {
    const { WIZARD_STEPS, wizardSchema } = await import("./schemas")
    for (const mode of ["auto", "routed", "always"]) expect(wizardSchema.shape.retrieval_mode.parse(mode)).toBe(mode)
    expect(wizardSchema.shape.retrieval_mode.safeParse("never").success).toBe(false)
    expect(WIZARD_STEPS.find((s) => s.id === "capabilities")?.fields).toContain("retrieval_mode")
  })
})

describe("wizardSchemaFor (kurum kısıtları, DZ5 adım 1)", () => {
  it("talimat sınırı kurumun değerinden gelir", () => {
    const prompt = "x".repeat(9000)
    const at = (n: number) => wizardSchemaFor({ ...TENANT_LIMITS_DEFAULT, assistant_prompt_max_chars: n })
    expect(at(20000).shape.system_prompt.safeParse(prompt).success).toBe(true)
    expect(at(8000).shape.system_prompt.safeParse(prompt).success).toBe(false)
  })

  it("seçim sınırı kurumdan: üç araç 'En fazla 2 araç.' ile reddedilir", () => {
    const tools = wizardSchemaFor({ ...TENANT_LIMITS_DEFAULT, tools_per_assistant: 2 }).shape.tools
    const r = tools.safeParse(["a", "b", "c"])
    expect(r.success).toBe(false)
    expect(r.error?.issues[0].message).toBe("En fazla 2 araç.")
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
