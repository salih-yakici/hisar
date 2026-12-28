import { readFileSync } from "node:fs"
import { join } from "node:path"
import { describe, expect, it } from "vitest"

import { retrievalModeValues } from "@/lib/api-types.gen"
import { TENANT_LIMITS_DEFAULT } from "@/lib/tenant-limits/defaults"

import { KEEP_PCT, outcomeForm, wizardSchema } from "./schemas"
import { OUTCOME_FIELD_NEW, OUTCOME_OFF, fromAssistant, optionalNumber } from "./wizard-values"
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
    const { wizardSchema } = await import("./schemas")
    const { WIZARD_STEPS } = await import("./wizard-steps")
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
      context_keep_pct: null,
      output_format: "markdown",
      system_prompt: "x",
      mcp: [],
      mcp_write: false,
      mcp_write_connections: null,
      code_exec: false,
      code_network: false,
      plan_mode: "when_needed",
      workflow: [],
      subtasks: false,
      user_memory: false,
      assistant_memory: false,
      plan_approval: false,
      task_memory: false,
      browser: false,
      browser_read_only: false,
      retrieval_mode: "auto",
      voice: {
        enabled: false,
        voice: "default",
        greeting: "",
        interruptions: true,
        silence_s: 20,
        max_minutes: 10,
        handoff: "",
        filler: true,
        filler_after_s: 2,
        silence_check: true,
        checklist: "",
        reasoning_effort: "",
      },
      outcome: OUTCOME_OFF,
      api_write: "off",
      api_auto_tools: [],
      delegates: [],
      stream: true,
      sampling: {},
      reasoning_effort: "",
      guard_profile: "",
      semantic_guard: true,
      guard_enabled: true,
    })
    expect(r.success).toBe(false)
    expect(r.error?.issues.map((i) => i.path[0])).toEqual(["name"])
  })

  it("API'de otomatik yazma en az bir araç ister; yazma kapalıysa aranmaz", async () => {
    const { wizardSchemaFor } = await import("./schemas")
    const values = {
      ...fromAssistant({
        name: "BT",
        collection_ids: [],
        definition: { model: "strong", system_prompt: "x", tools: [], mcp: ["jira"], mcp_write: true },
      } as never),
      api_write: "auto",
    }
    const issues = (over: object) =>
      wizardSchemaFor(TENANT_LIMITS_DEFAULT)
        .safeParse({ ...values, ...over })
        .error?.issues.map((i) => [i.path[0], i.message]) ?? []
    expect(issues({})).toEqual([["api_auto_tools", "En az bir araç seç ya da Onaylı'ya geç."]])
    expect(issues({ api_auto_tools: ["create_issue"] })).toEqual([])
    expect(issues({ api_write: "approve" })).toEqual([])
    expect(issues({ mcp_write: false })).toEqual([])
  })

  it("gelişmiş alanın aralığı seçili modelden; liste yokken yalnızca sayı (MAY)", async () => {
    const { wizardSchemaFor } = await import("./schemas")
    const topK = { name: "top_k" as const, integer: true, low: 1, high: 100, default: 20 }
    const models = [{ role: "strong", name: "hisar-qwen3.8-27b", context: 65536, sampling: [topK] }]
    const valid = fromAssistant({
      name: "İK",
      collection_ids: [],
      definition: { model: "strong", system_prompt: "x", tools: [] },
    } as never)
    const sampling = (schema: ReturnType<typeof wizardSchemaFor>, value: number | null) =>
      schema.safeParse({ ...valid, sampling: { top_k: value } }).success
    const withModels = wizardSchemaFor(TENANT_LIMITS_DEFAULT, models)
    expect(sampling(withModels, 40)).toBe(true)
    expect(sampling(withModels, null)).toBe(true)
    expect(sampling(withModels, 500)).toBe(false)
    expect(sampling(withModels, 20.5)).toBe(false)
    expect(sampling(wizardSchemaFor(TENANT_LIMITS_DEFAULT), 500)).toBe(true)
    // Başka adımdaki hata (boş ad) Gelişmiş denetimini atlatmaz (adım geçişi yalnızca o adımın alanlarına bakar)
    const issues = withModels.safeParse({ ...valid, name: " ", sampling: { top_k: 500 } }).error?.issues ?? []
    expect(issues.map((i) => i.path.join("."))).toEqual(["name", "sampling.top_k"])
  })
})

describe("Koruma kapalı (KYR)", () => {
  it("kapalı asistanda profil seçilemez; profil boşken ya da koruma açıkken geçer", async () => {
    const { wizardSchemaFor } = await import("./schemas")
    const schema = wizardSchemaFor(TENANT_LIMITS_DEFAULT)
    const valid = fromAssistant({
      name: "İK",
      collection_ids: [],
      definition: { model: "strong", system_prompt: "x", tools: [] },
    } as never)
    const issues = schema.safeParse({ ...valid, guard_enabled: false, guard_profile: "p2" }).error?.issues ?? []
    expect(issues.map((i) => [i.path.join("."), i.message])).toEqual([
      ["guard_profile", "Koruma kapalı asistanda profil seçilemez."],
    ])
    expect(schema.safeParse({ ...valid, guard_enabled: false, guard_profile: "" }).success).toBe(true)
    expect(schema.safeParse({ ...valid, guard_enabled: true, guard_profile: "p2" }).success).toBe(true)
  })
})

/** Üretilen portal şeması (`npm run gen:api`): backend `DefinitionIO.context_keep_pct` aralığı buradan okunur. */
type Bounds = { minimum?: number; maximum?: number }
const openapi = JSON.parse(readFileSync(join(import.meta.dirname, "../../lib/openapi.json"), "utf8")) as {
  components: { schemas: Record<string, { properties?: Record<string, { anyOf?: Bounds[] }> }> }
}

describe("özetten sonra aynen kalan kısım (BGD)", () => {
  const keep = wizardSchema.shape.context_keep_pct

  it("aralık backend şemasıyla aynı (openapi.json; kayma yok)", () => {
    const [range] = openapi.components.schemas.DefinitionIO.properties?.context_keep_pct.anyOf ?? []
    expect({ min: range.minimum, max: range.maximum }).toEqual(KEEP_PCT)
  })

  it("boş kutu null (kurum ayarı); sınırlar dahil tam sayı geçer, dışı ve kesirli reddedilir", () => {
    expect(optionalNumber("")).toBeNull()
    expect(optionalNumber("  ")).toBeNull()
    expect(optionalNumber(" 40 ")).toBe(40)
    expect(keep.parse(null)).toBeNull()
    expect(keep.parse(KEEP_PCT.min)).toBe(KEEP_PCT.min)
    expect(keep.parse(KEEP_PCT.max)).toBe(KEEP_PCT.max)
    for (const bad of [KEEP_PCT.min - 1, KEEP_PCT.max + 1, 25.5, Number.NaN])
      expect(keep.safeParse(bad).success, String(bad)).toBe(false)
    expect(keep.safeParse(KEEP_PCT.max + 1).error?.issues[0].message).toBe("10 ile 60 arasında bir sayı yaz.")
  })

  it("alan Davranış adımında", async () => {
    const { WIZARD_STEPS } = await import("./wizard-steps")
    expect(WIZARD_STEPS.find((s) => s.id === "behavior")?.fields).toContain("context_keep_pct")
  })

  it("adım sırası: Koruma adımı yok, Değerlendir Davranış ile Dene ve yayınla arasında (SAS)", async () => {
    const { WIZARD_STEPS } = await import("./wizard-steps")
    expect(WIZARD_STEPS.map((s) => s.id)).toEqual([
      "basics",
      "knowledge",
      "capabilities",
      "behavior",
      "evaluate",
      "try",
    ])
  })

  it("Çalışma biçimi anahtarları Davranış adımında (SAS: çizildikleri adım)", async () => {
    const { WIZARD_STEPS } = await import("./wizard-steps")
    const behavior = WIZARD_STEPS.find((s) => s.id === "behavior")?.fields
    const capabilities = WIZARD_STEPS.find((s) => s.id === "capabilities")?.fields
    const names = ["plan_mode", "workflow", "user_memory", "assistant_memory", "plan_approval", "task_memory"]
    for (const name of names) {
      expect(behavior, name).toContain(name)
      expect(capabilities, name).not.toContain(name)
    }
  })

  it("“İşi alt görevlere böl” Yetenekler › Alt asistanlar'da çizilir; hatası oraya döner (ATA K2)", async () => {
    const { WIZARD_STEPS } = await import("./wizard-steps")
    expect(WIZARD_STEPS.find((s) => s.id === "capabilities")?.fields).toContain("subtasks")
    expect(WIZARD_STEPS.find((s) => s.id === "behavior")?.fields).not.toContain("subtasks")
  })
})

describe("arama kipi (RM)", () => {
  it("üretilen her kip kabul edilir, değer kümesi dışı reddedilir; alan Bilgi tabanı adımında (ATA K1)", async () => {
    const { wizardSchema } = await import("./schemas")
    const { WIZARD_STEPS } = await import("./wizard-steps")
    for (const mode of retrievalModeValues) expect(wizardSchema.shape.retrieval_mode.parse(mode)).toBe(mode)
    expect(wizardSchema.shape.retrieval_mode.safeParse("never").success).toBe(false)
    expect(WIZARD_STEPS.find((s) => s.id === "knowledge")?.fields).toContain("retrieval_mode")
    expect(WIZARD_STEPS.find((s) => s.id === "capabilities")?.fields).not.toContain("retrieval_mode")
    // Belge araçlarının yazdığı `tools` Yetenekler'de kalır: sınır hatası Araçlar'da açılır (teslim notu 3)
    expect(WIZARD_STEPS.find((s) => s.id === "capabilities")?.fields).toContain("tools")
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
      voice: "default",
      greeting: "",
      interruptions: true,
      silence_s: 20,
      max_minutes: 10,
      handoff: "",
      filler: true,
      filler_after_s: 2,
      silence_check: true,
      reasoning_effort: "",
    }
    expect(voice.safeParse({ ...base, checklist: "a\nb" }).success).toBe(true)
    expect(voice.safeParse({ ...base, checklist: Array(11).fill("m").join("\n") }).success).toBe(false)
    expect(voice.safeParse({ ...base, checklist: "x".repeat(201) }).success).toBe(false)
  })
})

describe("görüşme sonucu şeması (GS, ADR-100; sunucu kurallarıyla aynı)", () => {
  const field = { ...OUTCOME_FIELD_NEW, key: "puan", type: "integer" as const, min: "1", max: "10" }
  const issues = (v: unknown) => (outcomeForm.safeParse(v).error?.issues ?? []).map((i) => i.path.join("."))

  it("kapalı ve boş şema geçerli; açık ama boş şema ad ve alan ister", () => {
    expect(outcomeForm.safeParse(OUTCOME_OFF).success).toBe(true)
    expect(issues({ ...OUTCOME_OFF, enabled: true })).toEqual(["name", "fields"])
  })

  it("geçerli şema geçer", () => {
    const ok = { enabled: true, name: "anket", fields: [field], when_field: "puan", when_equals: "5" }
    expect(outcomeForm.safeParse(ok).success).toBe(true)
  })

  it("tam sayı koşul değeri alanın aralığında olmalı (sunucu gibi)", () => {
    const at = (when_equals: string) => ({
      enabled: true,
      name: "anket",
      fields: [field],
      when_field: "puan",
      when_equals,
    })
    expect(outcomeForm.safeParse(at("10")).success).toBe(true)
    expect(issues(at("11"))).toEqual(["when_equals"])
    expect(issues(at("0"))).toEqual(["when_equals"])
  })

  it("açıklama uzunluğu sunucu gibi sadeleşmiş metinle ölçülür", () => {
    const spaced = { ...field, description: `a${" ".repeat(300)}b` }
    expect(
      outcomeForm.safeParse({ enabled: true, name: "anket", fields: [spaced], when_field: "", when_equals: "" }).success
    ).toBe(true)
  })

  it("geçersiz alanlar ilgili satıra düşer", () => {
    const bad = {
      enabled: true,
      name: "Anket Adı",
      fields: [
        { ...field, key: "Puan", min: "10", max: "1" },
        { ...field, key: "puan2", min: "1,5" },
        { ...OUTCOME_FIELD_NEW, key: "secim", type: "choice" as const, choices: "tek" },
        { ...OUTCOME_FIELD_NEW, key: "an", type: "datetime" as const, hours_start: "18:00", hours_end: "09:00" },
        { ...OUTCOME_FIELD_NEW, key: "tutar", type: "money" as const, currency: "lira" },
        { ...field, key: "puan2" },
      ],
      when_field: "an",
      when_equals: "",
    }
    expect(issues(bad)).toEqual([
      "name",
      "fields.0.key",
      "fields.0.max",
      "fields.1.min",
      "fields.2.choices",
      "fields.3.hours_end",
      "fields.4.currency",
      "fields.5.key",
      "when_field",
    ])
  })
})

describe("iş akışı doğrulaması (PY K2)", () => {
  const row = (text: string, required = false) => ({ text, required })

  it("plan modu kapalıyken satırlar denetlenmez (tanıma gitmez)", async () => {
    const { workflowIssues } = await import("./schemas")
    expect(workflowIssues({ plan_mode: "off", workflow: [row(""), row("x".repeat(300))] }, 1)).toEqual([])
  })

  it("açıkken boş ve uzun satır alanına, kurum sınırını aşan iş akışı köke düşer", async () => {
    const { workflowIssues } = await import("./schemas")
    const issues = workflowIssues(
      { plan_mode: "when_needed", workflow: [row(" "), row("x".repeat(201)), row("ok")] },
      2
    )
    expect(issues.map((i) => i.path.join("."))).toEqual(["workflow.0.text", "workflow.1.text", "workflow"])
    expect(issues.map((i) => i.message)).toEqual([
      "Satırı yaz ya da sil.",
      "En fazla 200 karakter.",
      "En fazla 2 satır.",
    ])
    expect(workflowIssues({ plan_mode: "always", workflow: [row("Bülteni oku", true)] }, 2)).toEqual([])
  })

  it("sihirbaz şeması kurumun plan_steps_per_run değerini kullanır", async () => {
    const { wizardSchemaFor } = await import("./schemas")
    const { TENANT_LIMITS_DEFAULT } = await import("@/lib/tenant-limits/defaults")
    const { newAssistantValues } = await import("./wizard-values")
    const values = {
      ...newAssistantValues(),
      name: "Plan",
      system_prompt: "x",
      plan_mode: "when_needed" as const,
      workflow: [row("a"), row("b")],
    }
    const strict = wizardSchemaFor({ ...TENANT_LIMITS_DEFAULT, plan_steps_per_run: 1 }).safeParse(values)
    expect(strict.success).toBe(false)
    expect(strict.error?.issues.map((i) => i.path.join("."))).toEqual(["workflow"])
    expect(wizardSchemaFor(TENANT_LIMITS_DEFAULT).safeParse(values).success).toBe(true)
  })
})
