import { act, renderHook } from "@testing-library/react"
import { useForm } from "react-hook-form"
import { describe, expect, it } from "vitest"

import { ApiError } from "@/lib/api-error"
import { samplingNameValues } from "@/lib/api-types.gen"
import { applyServerError } from "@/lib/form-errors"
import type { WizardValues } from "./schemas"
import type { Template } from "./types"
import {
  SERVER_ERROR_FIELDS,
  SERVER_FIELDS,
  SERVER_FIELD_MESSAGES,
  definitionOf,
  fromAssistant,
  fromTemplate,
  newAssistantValues,
} from "./wizard-values"

const template = (definition: Record<string, unknown>) =>
  ({ slug: "ik", definition: { model: "strong", system_prompt: "x", tools: [], ...definition } }) as unknown as Template

describe("sihirbaz değerleri › arama kipi (RM)", () => {
  it("şablonda kip yoksa varsayılan, varsa şablonun kipi", () => {
    expect(fromTemplate(template({})).retrieval_mode).toBe("always")
    expect(fromTemplate(template({ retrieval_mode: "auto" })).retrieval_mode).toBe("auto")
  })

  it("doküman araması seçiliyken kip tanıma gider; değilse varsayılan gider", () => {
    const values = fromAssistant({
      name: "İK",
      collection_ids: [],
      definition: { ...template({ retrieval_mode: "auto", tools: ["search_documents"] }).definition },
    } as never)
    expect(definitionOf(values, null).retrieval_mode).toBe("auto")
    expect(definitionOf({ ...values, tools: ["calculate"] }, null).retrieval_mode).toBe("always")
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
    expect(definitionOf(values, null).outcome).toEqual(io)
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
    expect(definitionOf(values, null).voice).toMatchObject({
      greeting: "Merhaba",
      max_minutes: 5,
      checklist: ["Puan alındı mı?"],
    })
    expect(definitionOf(values, null).outcome).toEqual(io)
  })

  it("şablondaki şema forma gelir; şemasız asistan tanımına şema gitmez", () => {
    expect(fromTemplate(template({ outcome: io })).outcome?.name).toBe("memnuniyet-anketi")
    const bare = fromAssistant({ name: "Destek", collection_ids: [], definition: template({}).definition } as never)
    expect(definitionOf(bare, null).outcome).toBeNull()
  })

  it("kapatılan ama alanlı şema korunur; evet/hayır ve tam sayı koşulu doğru türle gider", () => {
    const values = fromAssistant({
      name: "A",
      collection_ids: [],
      definition: template({ outcome: io }).definition,
    } as never)
    expect(definitionOf({ ...values, outcome: { ...values.outcome, enabled: false } }, null).outcome?.enabled).toBe(
      false
    )
    const boolField = { ...values.outcome.fields[0], key: "aranmali", type: "boolean" as const }
    const withBool = { ...values.outcome, fields: [boolField], when_field: "aranmali", when_equals: "false" }
    expect(definitionOf({ ...values, outcome: withBool }, null).outcome?.record_when).toEqual({
      field: "aranmali",
      equals: false,
    })
    const withInt = { ...values.outcome, when_field: "puan", when_equals: "7" }
    expect(definitionOf({ ...values, outcome: withInt }, null).outcome?.record_when).toEqual({
      field: "puan",
      equals: 7,
    })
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
    expect(definitionOf(assistant({ context_keep_pct: 50 }), null).context_keep_pct).toBe(50)
    expect(definitionOf(assistant({}), null).context_keep_pct).toBeNull()
  })
})

describe("sihirbaz değerleri › gelişmiş ayarlar (MAY)", () => {
  const assistant = (definition: Record<string, unknown>) =>
    fromAssistant({ name: "İK", collection_ids: [], definition: template(definition).definition } as never)
  const topK = { name: "top_k" as const, integer: true, low: 1, high: 100, default: 20 }
  const topP = { name: "top_p" as const, integer: false, low: 0.05, high: 1, default: 0.8, step: 0.05 }

  // Boş alan `null`: formdaki boş kutuyla aynı değer (TPD)
  const empty = Object.fromEntries(samplingNameValues.map((n) => [n, null]))

  it("şablon gelişmiş ayar taşımaz; asistanın değeri forma gelir", () => {
    expect(fromTemplate(template({ sampling: { top_k: 5 } })).sampling).toEqual(empty)
    expect(assistant({ sampling: { top_k: 40 } }).sampling).toEqual({ ...empty, top_k: 40 })
    expect(assistant({}).sampling).toEqual(empty)
    expect(newAssistantValues().sampling).toEqual(empty)
  })

  it("boş alan gitmez; hiç değer yoksa tanımda sampling yok (K2)", () => {
    const values = { ...assistant({}), sampling: { top_k: null, top_p: null } }
    expect(definitionOf(values, [topK, topP])).not.toHaveProperty("sampling")
    expect(definitionOf({ ...values, sampling: { top_k: 40, top_p: null } }, [topK, topP]).sampling).toEqual({
      top_k: 40,
    })
  })

  it("modelin şemasında olmayan ya da aralık dışı değer gitmez (model değişince arka uç 422 vermez)", () => {
    const values = { ...assistant({}), sampling: { top_k: 40, top_p: 0.9, min_p: 0.1 } }
    expect(definitionOf(values, [topP]).sampling).toEqual({ top_p: 0.9 })
    expect(definitionOf(values, [])).not.toHaveProperty("sampling")
    expect(definitionOf({ ...values, sampling: { top_k: 500 } }, [topK])).not.toHaveProperty("sampling")
  })

  it("şema bilinmezken (liste yüklenmedi) dolu değerler olduğu gibi gider", () => {
    const values = { ...assistant({}), sampling: { top_k: 40, top_p: null } }
    expect(definitionOf(values, null).sampling).toEqual({ top_k: 40 })
  })
})

describe("sihirbaz değerleri › sunucu alanları (MAY)", () => {
  it("alanlı 422'de Gelişmiş alanları da forma yazılır (sampling.<ad>)", () => {
    expect(SERVER_FIELDS).toContain("sampling.top_k")
    expect(SERVER_FIELDS).toContain("model")
  })
})

describe("sihirbaz değerleri › koruma profili (KS)", () => {
  const base = () => fromAssistant({ name: "İK", collection_ids: [], definition: template({}).definition } as never)

  it("profil yazılmamışsa boş (kurum varsayılanı), anlamsal denetim açık", () => {
    const v = base()
    expect(v.guard_profile).toBe("")
    expect(v.semantic_guard).toBe(true)
    expect(definitionOf(v, null)).toMatchObject({ guard_profile: null, semantic_guard: true })
  })

  it("seçilen profil ve kapalı anahtar tanıma gider", () => {
    expect(definitionOf({ ...base(), guard_profile: "p2", semantic_guard: false }, null)).toMatchObject({
      guard_profile: "p2",
      semantic_guard: false,
    })
  })

  it("guard_semantic_required ve guard_profile_not_found alana yazılır", () => {
    const { result } = renderHook(() => useForm<WizardValues>({ defaultValues: base() }))
    act(() =>
      applyServerError(
        result.current,
        new ApiError(409, "guard_semantic_required", "r"),
        SERVER_ERROR_FIELDS,
        SERVER_FIELDS
      )
    )
    expect(result.current.getFieldState("semantic_guard").error?.message).toMatch(/anahtar kapatılamaz/)
    act(() =>
      applyServerError(
        result.current,
        new ApiError(404, "guard_profile_not_found", "r"),
        SERVER_ERROR_FIELDS,
        SERVER_FIELDS
      )
    )
    expect(result.current.getFieldState("guard_profile").error?.message).toMatch(/Koruma profili bulunamadı/)
  })
})

describe("sihirbaz değerleri › alt asistan hataları (ATA K3)", () => {
  it("delegate_cycle ve delegate_invalid alana yazılır; alan Yetenekler adımında (kayıt hatası oraya döner)", async () => {
    const { WIZARD_STEPS } = await import("./wizard-steps")
    const base = fromAssistant({ name: "İK", collection_ids: [], definition: template({}).definition } as never)
    const { result } = renderHook(() => useForm<WizardValues>({ defaultValues: base }))
    for (const code of ["delegate_cycle", "delegate_invalid"]) {
      act(() => result.current.clearErrors())
      act(() => applyServerError(result.current, new ApiError(422, code, "r"), SERVER_ERROR_FIELDS, SERVER_FIELDS))
      expect(result.current.getFieldState("delegates").invalid, code).toBe(true)
      expect(result.current.formState.errors.root, code).toBeUndefined()
      const first = WIZARD_STEPS.findIndex((s) =>
        (s.fields as readonly string[]).some((f) => result.current.getFieldState(f as keyof WizardValues).invalid)
      )
      expect(WIZARD_STEPS[first]?.id, code).toBe("capabilities")
    }
  })
})

describe("sihirbaz değerleri › Koruma kapalı (KYR)", () => {
  const base = () => fromAssistant({ name: "İK", collection_ids: [], definition: template({}).definition } as never)

  it("yazılmamışsa koruma açık; açık tanım guard_enabled: true taşır", () => {
    expect(base().guard_enabled).toBe(true)
    expect(definitionOf(base(), null)).toMatchObject({ guard_enabled: true, guard_profile: null })
  })

  it("kayıtlı kapalı tanım forma kapalı gelir", () => {
    const v = fromAssistant({
      name: "İK",
      collection_ids: [],
      definition: template({ guard_enabled: false }).definition,
    } as never)
    expect(v.guard_enabled).toBe(false)
  })

  it("kapalıyken gönderilen gövdede profil yok, guard_enabled: false", () => {
    expect(definitionOf({ ...base(), guard_enabled: false, guard_profile: "p2" }, null)).toMatchObject({
      guard_enabled: false,
      guard_profile: null,
    })
  })
})

describe("sihirbaz değerleri › plan modu ve iş akışı (PY)", () => {
  const assistant = (definition: Record<string, unknown>) =>
    fromAssistant({ name: "Z", collection_ids: [], definition: { ...template(definition).definition } } as never)

  it("yeni asistan Kapalı, iş akışısız (PYV kabul 1)", async () => {
    const { newAssistantValues } = await import("./wizard-values")
    expect(newAssistantValues()).toMatchObject({ plan_mode: "off", workflow: [], plan_approval: false })
  })

  it("saklı tanım: anahtar yok = Kapalı, plan_mode varsa o (eski planning'i sunucu plan_mode'a çevirir)", () => {
    expect(assistant({}).plan_mode).toBe("off")
    expect(assistant({ plan_mode: "always" }).plan_mode).toBe("always")
  })

  it("şablondan yeni asistan: anahtarsız şablon Kapalı, şablonun açık modu geçerli (PYV kabul 1, 2)", async () => {
    const { newAssistantValues } = await import("./wizard-values")
    expect(newAssistantValues(template({})).plan_mode).toBe("off")
    expect(newAssistantValues(template({ plan_mode: "off" })).plan_mode).toBe("off")
    expect(newAssistantValues(template({ plan_mode: "always" })).plan_mode).toBe("always")
    expect(fromTemplate(template({})).plan_mode).toBe("off")
    expect(fromTemplate(template({ plan_mode: "off" })).plan_mode).toBe("off")
  })

  it("açık modda iş akışı kırpılarak, plan onayıyla gider", () => {
    const v = assistant({
      plan_mode: "always",
      plan_approval: true,
      workflow: [{ text: "Bülteni oku", required: true }],
    })
    expect(v.workflow).toEqual([{ text: "Bülteni oku", required: true }])
    const d = definitionOf({ ...v, workflow: [...v.workflow, { text: "  Rapor yaz ", required: false }] }, null)
    expect(d).toMatchObject({ plan_mode: "always", plan_approval: true })
    expect(d.workflow).toEqual([
      { text: "Bülteni oku", required: true },
      { text: "Rapor yaz", required: false },
    ])
  })

  it("Kapalı modda plan onayı ve iş akışı gitmez: eski plan_approval: true tanımı 422 almaz (teslim notu 8)", () => {
    const v = assistant({ plan_approval: true, workflow: [{ text: "a", required: false }] })
    expect(v.plan_mode).toBe("off")
    expect(definitionOf(v, null)).toMatchObject({
      plan_mode: "off",
      plan_approval: false,
      workflow: [],
    })
  })

  it("sunucunun plan_mode_off / workflow 422'si alana yazılır", () => {
    const { result } = renderHook(() => useForm<WizardValues>())
    const error = new ApiError(422, "validation_error", "x", [{ field: "workflow", issue: "plan_mode_off" }])
    act(() => applyServerError(result.current, error, SERVER_ERROR_FIELDS, SERVER_FIELDS))
    expect(result.current.getFieldState("workflow").error?.message).toBe("Geçersiz değer.")
  })
})

describe("sihirbaz değerleri › düşünme seviyesi (RE)", () => {
  const QWEN4 = { levels: ["none", "low", "high", "xhigh"], default: "none", suggested: "high" } as const
  const spec = { ...QWEN4, levels: [...QWEN4.levels] }
  const saved = (definition: Record<string, unknown>) =>
    fromAssistant({ name: "İK", collection_ids: [], definition: template(definition).definition } as never)
  const voice = { voice: "default", greeting: "", interruptions: true, silence_s: 20, max_minutes: 10, handoff: "" }

  it("kayıtlı asistan: alan yoksa boş ve tanıma gitmez (sürüm ve parmak izi değişmez, K1)", () => {
    const v = saved({})
    expect(v.reasoning_effort).toBe("")
    expect(v.voice.reasoning_effort).toBe("")
    expect(definitionOf(v, null, spec)).not.toHaveProperty("reasoning_effort")
    expect(definitionOf(v, null)).not.toHaveProperty("reasoning_effort")
  })

  it("seçilen seviye gider; listede olmayan gitmez; yetenek bilinmiyorsa dolu değer gider (arka uç denetler)", () => {
    const v = saved({ reasoning_effort: "low" })
    expect(v.reasoning_effort).toBe("low")
    expect(definitionOf(v, null, spec).reasoning_effort).toBe("low")
    expect(definitionOf({ ...v, reasoning_effort: "max" }, null, spec)).not.toHaveProperty("reasoning_effort")
    expect(definitionOf(v, null, null)).not.toHaveProperty("reasoning_effort")
    expect(definitionOf(v, null).reasoning_effort).toBe("low")
  })

  it("ses kanalının seviyesi kanalda gider; boşken ses sözlüğünde yok", () => {
    const v = saved({ voice: { ...voice, reasoning_effort: "none" } })
    expect(v.voice.reasoning_effort).toBe("none")
    expect(definitionOf(v, null, spec).voice).toMatchObject({ reasoning_effort: "none" })
    expect(definitionOf(saved({ voice }), null, spec).voice).not.toHaveProperty("reasoning_effort")
  })

  it("yeni asistan boş başlar (ön değer model listesi gelince); şablon seviye taşımaz", () => {
    expect(newAssistantValues().reasoning_effort).toBe("")
    expect(newAssistantValues(template({ reasoning_effort: "high" })).reasoning_effort).toBe("")
    expect(newAssistantValues().voice.reasoning_effort).toBe("")
  })

  it("422 (`issue: unsupported`) alanın altına Türkçe metinle düşer; tanımda da seste de", () => {
    const { result } = renderHook(() => useForm<WizardValues>({ defaultValues: saved({}) }))
    const error = new ApiError(422, "validation_error", "r", [
      { field: "reasoning_effort", issue: "unsupported" },
      { field: "voice.reasoning_effort", issue: "unsupported" },
    ])
    act(() => applyServerError(result.current, error, SERVER_ERROR_FIELDS, SERVER_FIELDS, SERVER_FIELD_MESSAGES))
    const message = "Bu model bu düşünme seviyesini desteklemiyor"
    expect(result.current.getFieldState("reasoning_effort").error?.message).toBe(message)
    expect(result.current.getFieldState("voice.reasoning_effort").error?.message).toBe(message)
  })
})

describe("sihirbaz değerleri › görüşme sesi (GSS Kabul 4)", () => {
  const channel = { greeting: "", interruptions: true, silence_s: 20, max_minutes: 10, handoff: "" }
  const saved = (voice: string) =>
    fromAssistant({
      name: "Destek",
      collection_ids: [],
      definition: template({ voice: { ...channel, voice } }).definition,
    } as never)

  it("yeni asistanda ses kanalı açılınca seçili ses Duru", () => {
    expect(newAssistantValues().voice.voice).toBe("duru")
  })

  it('kayıtlı örneksiz "default" Duru seçili gelir ve kaydedilince duru yazılır; öteki ses aynen', () => {
    expect(saved("default").voice.voice).toBe("duru")
    expect(definitionOf(saved("default"), null).voice).toMatchObject({ voice: "duru" })
    expect(saved("ebru").voice.voice).toBe("ebru")
    expect(definitionOf(saved("ebru"), null).voice).toMatchObject({ voice: "ebru" })
  })
})
