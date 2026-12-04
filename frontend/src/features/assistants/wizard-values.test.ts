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

describe("sihirbaz değerleri › görüşme sonucu (GS, ADR-100)", () => {
  const io = {
    enabled: true,
    name: "memnuniyet-anketi",
    fields: [
      { key: "onay", type: "choice", description: "Katıldı mı", rule: { values: ["evet", "hayır"] } },
      { key: "puan", type: "integer", description: "Puan", rule: { min: 1, max: 10 } },
      { key: "an", type: "datetime", description: "Uygun an", rule: { business_hours: ["09:00", "18:00"] } },
      { key: "tutar", type: "money", description: "Tutar", rule: { currency: "TRY", max: 500.5 } },
    ],
    record_when: { field: "onay", equals: "evet" },
  } as const

  it("tanımdaki şema forma gelir ve aynen geri gider (kayıp yok)", () => {
    const values = fromAssistant({
      name: "Anket",
      collection_ids: [],
      definition: template({ outcome: io }).definition,
    } as never)
    expect(values.outcome.fields.map((f) => f.key)).toEqual(["onay", "puan", "an", "tutar"])
    expect(values.outcome.fields[0].choices).toBe("evet\nhayır")
    expect(definitionOf(values).outcome).toEqual(io)
  })

  it("sesli ve şemalı şablon: ses kanalı ve şema forma gelir, tanıma aynen gider (GS 6b)", () => {
    const voice = {
      voice: "default",
      greeting: "Merhaba",
      interruptions: true,
      silence_s: 20,
      max_minutes: 5,
      handoff: "",
      checklist: ["Puan alındı mı?"],
    }
    const values = {
      ...fromAssistant({ name: "A", collection_ids: [], definition: template({}).definition } as never),
      ...fromTemplate(template({ voice, outcome: io })),
    }
    expect(values.voice.enabled).toBe(true)
    expect(definitionOf(values).voice).toMatchObject({
      greeting: "Merhaba",
      max_minutes: 5,
      checklist: ["Puan alındı mı?"],
    })
    expect(definitionOf(values).outcome).toEqual(io)
  })

  it("şablondaki şema forma gelir; şemasız asistan tanımına şema gitmez", () => {
    expect(fromTemplate(template({ outcome: io })).outcome?.name).toBe("memnuniyet-anketi")
    const bare = fromAssistant({ name: "Destek", collection_ids: [], definition: template({}).definition } as never)
    expect(definitionOf(bare).outcome).toBeNull()
  })

  it("kapatılan ama alanlı şema korunur; evet/hayır ve tam sayı koşulu doğru türle gider", () => {
    const values = fromAssistant({
      name: "A",
      collection_ids: [],
      definition: template({ outcome: io }).definition,
    } as never)
    expect(definitionOf({ ...values, outcome: { ...values.outcome, enabled: false } }).outcome?.enabled).toBe(false)
    const boolField = { ...values.outcome.fields[0], key: "aranmali", type: "boolean" as const }
    const withBool = { ...values.outcome, fields: [boolField], when_field: "aranmali", when_equals: "false" }
    expect(definitionOf({ ...values, outcome: withBool }).outcome?.record_when).toEqual({
      field: "aranmali",
      equals: false,
    })
    const withInt = { ...values.outcome, when_field: "puan", when_equals: "7" }
    expect(definitionOf({ ...values, outcome: withInt }).outcome?.record_when).toEqual({ field: "puan", equals: 7 })
  })
})

describe("sihirbaz değerleri › özetten sonra kalan kısım (BGD)", () => {
  const assistant = (definition: Record<string, unknown>) =>
    fromAssistant({ name: "İK", collection_ids: [], definition: template(definition).definition } as never)

  it("şablonda ya da asistanda yoksa null (kurum ayarı), varsa değeri", () => {
    expect(fromTemplate(template({})).context_keep_pct).toBeNull()
    expect(fromTemplate(template({ context_keep_pct: 30 })).context_keep_pct).toBe(30)
    expect(assistant({}).context_keep_pct).toBeNull()
    expect(assistant({ context_keep_pct: 50 }).context_keep_pct).toBe(50)
  })

  it("tanıma aynen gider; boş null olarak gider", () => {
    expect(definitionOf(assistant({ context_keep_pct: 50 })).context_keep_pct).toBe(50)
    expect(definitionOf(assistant({})).context_keep_pct).toBeNull()
  })
})
