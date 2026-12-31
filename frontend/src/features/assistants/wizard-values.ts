/** Sihirbaz değerleri: boş / şablondan / asistandan form değerleri ve tanıma çevirme (saf). */
import { outcomeChoices, outcomeNumber } from "@/features/assistants/schemas"
import type { OutcomeFieldValues, OutcomeValues } from "@/features/assistants/schemas"
import { checklistItems, wizardSchema } from "@/features/assistants/schemas"
import type { WizardValues } from "@/features/assistants/schemas"
import type { Assistant, Definition, Template } from "@/features/assistants/types"
import { DEFAULT_RETRIEVAL_MODE, NEW_ASSISTANT_RETRIEVAL_MODE, RETRIEVAL_TOOL } from "@/features/assistants/retrieval"
import { writableSystems } from "@/features/assistants/write-connections"
import { DEFAULT_PLAN_MODE, storedPlanMode, storedWorkflow } from "@/features/assistants/plan-mode"
import { samplingNameValues } from "@/lib/api-types.gen"
import { CALL_VOICE } from "@/lib/voice"
import { callVoiceOf } from "@/lib/voices/choices"
import { cleanSampling, filledSampling, type SamplingParam } from "@/lib/models/sampling"
import { REASONING_UNSUPPORTED, reasoningOf, type ReasoningSpec } from "@/lib/models/reasoning"

export const FIELD_NAMES = wizardSchema.keyof().options
/** Sunucunun alanlı 422'si (`applyServerError`): üst alanlar ve Gelişmiş alanları (`sampling.<ad>`, MAY). */
export const SERVER_FIELDS = [
  ...FIELD_NAMES,
  ...samplingNameValues.map((n) => `sampling.${n}` as const),
  "voice.reasoning_effort", // seste düşünme (RE)
] as const
/** Alanlı 422'nin alana özgü metni (yoksa "Geçersiz değer."): modelin listesinde olmayan düşünme seviyesi (RE). */
export const SERVER_FIELD_MESSAGES = {
  reasoning_effort: REASONING_UNSUPPORTED,
  "voice.reasoning_effort": REASONING_UNSUPPORTED,
}
/** Alana yazılan sunucu hata kodları (kod → alan). */
export const SERVER_ERROR_FIELDS = {
  tool_limit_reached: "tools",
  assistant_limit_reached: "name",
  guard_profile_not_found: "guard_profile", // KS: başka kurumun ya da silinmiş profil
  guard_semantic_required: "semantic_guard", // KS K1: taban anlamsal denetim istiyor
  delegate_cycle: "delegates", // ATA: iki yönlü bağ Alt asistanlar bölümünde (sunucu kuralı tek kaynak, K3)
  delegate_invalid: "delegates", // ATA: yayında olmayan / kendisi / başka kurumun asistanı
} as const

/** Ses kanalı kapalıyken formun başlangıç değeri (backend `VoiceChannel` varsayılanları; ses görüşme sesi Duru, GSS
 * Kabul 4: örneksiz "default" görüşmede kullanılmaz). */
export const VOICE_OFF: WizardValues["voice"] = {
  enabled: false,
  voice: CALL_VOICE,
  greeting: "",
  interruptions: true,
  silence_s: 20,
  max_minutes: 10,
  handoff: "",
  filler: true,
  filler_after_s: 2,
  silence_check: true,
  checklist: "",
  reasoning_effort: "", // seste düşünme: model varsayılanı, Kapalı (RE K1)
}

/** Sonuç şeması yokken formun başlangıç değeri (tanıma gitmez). */
export const OUTCOME_OFF: OutcomeValues = { enabled: false, name: "", fields: [], when_field: "", when_equals: "" }

/** Yeni alan satırı (tür: metin). */
export const OUTCOME_FIELD_NEW: OutcomeFieldValues = {
  key: "",
  type: "text",
  description: "",
  min: "",
  max: "",
  choices: "",
  max_length: "",
  min_days: "",
  max_days: "",
  hours_start: "",
  hours_end: "",
  currency: "TRY",
}

/** Boş örnekleme ayarları (MAY): bilinen her ad `null`. Girdiler boş kutuyu `null` yazar; başlangıçta ad hiç yoksa
 * form dokunulmadan kirli sayılır ve kaydedilince temizlenmez (TPD). */
const SAMPLING_EMPTY: WizardValues["sampling"] = Object.fromEntries(samplingNameValues.map((n) => [n, null]))

/** Boş asistan (şablonsuz): araçsız, genel bir talimatla başlar; hepsi sonraki adımlarda değişir. */
export const BLANK: Partial<WizardValues> = {
  template_slug: "",
  tools: [],
  skills: [],
  stream: true,
  model: "strong",
  temperature: 0.2,
  max_tool_calls: 8,
  context_keep_pct: null,
  output_format: "markdown",
  sampling: SAMPLING_EMPTY,
  system_prompt:
    "Sen kurumun asistanısın. Sorulara kısa, doğru ve Türkçe cevap ver. Bilmediğin ya da araçlardan gelmeyen bilgiyi uydurma.",
}
/** Sayı kutusunun metni → form değeri: boş = null (kurum ayarı), değilse sayı (aralığı şema denetler). */
export const optionalNumber = (raw: unknown): number | null => {
  const text = String(raw ?? "").trim()
  return text === "" ? null : Number(text)
}

type OutcomeIO = NonNullable<Definition["outcome"]>
type OutcomeFieldIO = NonNullable<OutcomeIO["fields"]>[number]

const text = (v: unknown) => (v === undefined || v === null ? "" : String(v))

/** Tanımdaki sonuç şeması → form (GS, ADR-100); yoksa kapalı ve boş. */
export function outcomeValues(io: Definition["outcome"]): OutcomeValues {
  if (!io) return OUTCOME_OFF
  const fields = (io.fields ?? []).map((f): OutcomeFieldValues => {
    const rule = f.rule ?? {}
    const hours = Array.isArray(rule.business_hours) ? rule.business_hours.map(text) : []
    return {
      ...OUTCOME_FIELD_NEW,
      key: f.key,
      type: f.type,
      description: f.description,
      min: text(rule.min),
      max: text(rule.max),
      choices: Array.isArray(rule.values) ? rule.values.map(text).join("\n") : "",
      max_length: text(rule.max_length),
      min_days: text(rule.min_days),
      max_days: text(rule.max_days),
      hours_start: hours[0] ?? "",
      hours_end: hours[1] ?? "",
      currency: text(rule.currency) || OUTCOME_FIELD_NEW.currency,
    }
  })
  const when = io.record_when
  return {
    enabled: io.enabled,
    name: io.name,
    fields,
    when_field: when?.field ?? "",
    when_equals: when === null || when === undefined ? "" : String(when.equals),
  }
}

function ruleOf(f: OutcomeFieldValues): Record<string, unknown> {
  const num = (s: string) => outcomeNumber(s)
  const pick = (entries: [string, unknown][]) => Object.fromEntries(entries.filter(([, v]) => v !== undefined))
  switch (f.type) {
    case "integer":
      return pick([
        ["min", num(f.min)],
        ["max", num(f.max)],
      ])
    case "money":
      return pick([
        ["currency", f.currency.trim() || "TRY"],
        ["min", num(f.min)],
        ["max", num(f.max)],
      ])
    case "choice":
      return { values: outcomeChoices(f.choices) }
    case "text":
      return pick([["max_length", num(f.max_length)]])
    case "date":
      return pick([
        ["min_days", num(f.min_days)],
        ["max_days", num(f.max_days)],
      ])
    case "datetime":
      return pick([
        ["min_days", num(f.min_days)],
        ["max_days", num(f.max_days)],
        ["business_hours", f.hours_start && f.hours_end ? [f.hours_start, f.hours_end] : undefined],
      ])
    default:
      return {}
  }
}

/** Form → tanımdaki sonuç şeması; kapalı ve boşsa null (tanıma gitmez). Kapalı ama alanlıysa korunur. */
export function outcomeOf(v: OutcomeValues): OutcomeIO | null {
  if (!v.enabled && v.fields.length === 0) return null
  const fields = v.fields.map((f): OutcomeFieldIO => ({
    key: f.key.trim(),
    type: f.type,
    description: f.description.trim(),
    rule: ruleOf(f),
  }))
  const target = v.fields.find((f) => f.key.trim() === v.when_field)
  const equals =
    target?.type === "boolean"
      ? v.when_equals === "true"
      : target?.type === "integer"
        ? (outcomeNumber(v.when_equals) ?? 0)
        : v.when_equals
  return {
    enabled: v.enabled,
    name: v.name.trim(),
    fields,
    record_when: target ? { field: target.key.trim(), equals } : null,
  }
}

/** Tanımdaki ses kanalı → form (asistandan da şablondan da aynı; yoksa kapalı). Kayıtlı "default" Duru seçili gelir;
 * kaydedilince tanıma `duru` yazılır (görüşmede zaten Duru konuşuyordu, GSS Kabul 4). */
export function voiceValues(voice: Definition["voice"]): WizardValues["voice"] {
  return voice
    ? {
        ...voice,
        voice: callVoiceOf(voice.voice),
        enabled: true,
        filler: voice.filler ?? true,
        filler_after_s: voice.filler_after_s ?? 2,
        silence_check: voice.silence_check ?? true,
        checklist: (voice.checklist ?? []).join("\n"),
        reasoning_effort: voice.reasoning_effort ?? "",
      }
    : VOICE_OFF
}

export function fromTemplate(t: Template): Partial<WizardValues> {
  const d = t.definition
  return {
    template_slug: t.slug,
    tools: d.tools,
    skills: d.skills ?? [],
    mcp: [],
    mcp_write: false,
    mcp_write_connections: [], // yazma izni sistem başına, kapalı başlar (ARC)
    stream: d.stream ?? true,
    model: d.model,
    temperature: d.temperature ?? 0.2,
    max_tool_calls: d.max_tool_calls ?? 8,
    context_keep_pct: d.context_keep_pct ?? null,
    output_format: d.output_format ?? "markdown",
    retrieval_mode: d.retrieval_mode ?? DEFAULT_RETRIEVAL_MODE,
    // Plan modu şablondan; şablon vermiyorsa Kapalı (PYV kabul 1), saklı tanımla aynı kural (`storedPlanMode`).
    plan_mode: storedPlanMode(d),
    workflow: storedWorkflow(d),
    voice: voiceValues(d.voice), // memnuniyet şablonu gibi sesli şablonlar (GS 6b)
    outcome: outcomeValues(d.outcome),
    sampling: SAMPLING_EMPTY, // şablon gelişmiş ayar taşımaz (MAY)
    system_prompt: d.system_prompt,
  }
}
/** Yeni asistanın form değerleri: boş taban, şablon seçildiyse adı ve şablonun tanımı (sihirbazdan taşındı, SAS). */
export function newAssistantValues(template?: Template): WizardValues {
  return {
    template_slug: "",
    name: template?.name ?? "",
    description: "",
    collection_ids: [],
    tools: [],
    skills: [],
    mcp: [],
    mcp_write: false,
    mcp_write_connections: [], // yazma izni sistem başına, kapalı başlar (ARC)
    code_exec: false,
    code_network: false,
    plan_mode: DEFAULT_PLAN_MODE, // yeni asistanda Kapalı (PYV kabul 1)
    workflow: [],
    subtasks: false,
    user_memory: false,
    assistant_memory: false,
    plan_approval: false,
    task_memory: false,
    browser: false,
    browser_read_only: false,
    retrieval_mode: NEW_ASSISTANT_RETRIEVAL_MODE,
    voice: VOICE_OFF,
    outcome: OUTCOME_OFF,
    api_write: "off",
    api_auto_tools: [],
    delegates: [],
    stream: true,
    model: "strong",
    temperature: 0.2,
    max_tool_calls: 8,
    context_keep_pct: null,
    output_format: "markdown",
    sampling: SAMPLING_EMPTY, // yeni asistanda gelişmiş ayar yok: model kendi önerisiyle (MAY)
    reasoning_effort: "", // model listesi gelince modelin önerisi (`useReasoningSync`, RE K1); şablon taşımaz
    system_prompt: "",
    guard_profile: "", // kurum varsayılanı (KS)
    semantic_guard: true,
    guard_enabled: true, // koruma açık (KYR)
    ...(template ? fromTemplate(template) : BLANK),
  }
}
export function fromAssistant(a: Assistant): WizardValues {
  const d = a.definition
  return {
    template_slug: a.template_slug ?? "",
    name: a.name,
    description: a.description ?? "",
    collection_ids: a.collection_ids,
    tools: d.tools,
    skills: d.skills ?? [],
    mcp: d.mcp ?? [],
    mcp_write: d.mcp_write ?? false,
    mcp_write_connections: d.mcp_write_connections ?? null, // null = ARC öncesi; dokunulmazsa öyle kalır
    code_exec: d.code_exec ?? false,
    code_network: d.code_network ?? false,
    plan_mode: storedPlanMode(d),
    workflow: storedWorkflow(d),
    subtasks: d.subtasks ?? false,
    user_memory: d.user_memory ?? false,
    assistant_memory: d.assistant_memory ?? false,
    plan_approval: d.plan_approval ?? false,
    task_memory: d.task_memory ?? false,
    browser: d.browser ?? false,
    browser_read_only: d.browser_read_only ?? false,
    retrieval_mode: d.retrieval_mode ?? DEFAULT_RETRIEVAL_MODE,
    voice: voiceValues(d.voice),
    outcome: outcomeValues(d.outcome),
    api_write: d.api_write ?? "off",
    api_auto_tools: d.api_auto_tools ?? [],
    delegates: d.delegates ?? [],
    stream: d.stream ?? true,
    model: d.model,
    temperature: d.temperature ?? 0.2,
    max_tool_calls: d.max_tool_calls ?? 8,
    context_keep_pct: d.context_keep_pct ?? null,
    output_format: d.output_format ?? "markdown",
    sampling: { ...SAMPLING_EMPTY, ...d.sampling },
    reasoning_effort: d.reasoning_effort ?? "", // boş = gönderilmez; kayıtlı asistan değişmez (RE K1)
    system_prompt: d.system_prompt,
    guard_profile: d.guard_profile ?? "",
    semantic_guard: d.semantic_guard ?? true, // yazılmamış = açık (K1)
    guard_enabled: d.guard_enabled ?? true, // yazılmamış = açık (KYR)
  }
}
/** Form → tanım. `sampling`: seçili modelin şeması (`samplingParamsFor`); yalnızca geçerli değerler gider, boş alan
 * gitmez (K2). Şema bilinmiyorsa (`null`, liste yüklenmedi) dolu değerler olduğu gibi gider, arka uç denetler.
 * `reasoning`: modelin düşünme yeteneği (`reasoningSpecFor`; RE); boş ya da listede olmayan seviye gitmez. */
export function definitionOf(
  v: WizardValues,
  sampling: readonly SamplingParam[] | null,
  reasoning?: ReasoningSpec | null
): Definition {
  const values = sampling ? cleanSampling(v.sampling, sampling) : filledSampling(v.sampling)
  const effort = reasoningOf(v.reasoning_effort, reasoning)
  const voiceEffort = reasoningOf(v.voice.reasoning_effort, reasoning)
  const writes = writableSystems(v)
  return {
    max_tool_calls: v.max_tool_calls,
    context_keep_pct: v.context_keep_pct,
    model: v.model,
    system_prompt: v.system_prompt.trim(),
    tools: v.tools,
    skills: v.skills,
    mcp: v.mcp,
    mcp_write: writes.length > 0,
    mcp_write_connections: v.mcp_write_connections && writes,
    code_exec: v.code_exec,
    code_network: v.code_exec && v.code_network,
    // Plan (PY): kapalı modda iş akışı ve plan onayı gitmez (sunucu 422 `plan_mode_off`; teslim notu 8)
    plan_mode: v.plan_mode,
    workflow: v.plan_mode === "off" ? [] : v.workflow.map((w) => ({ text: w.text.trim(), required: w.required })),
    subtasks: v.subtasks,
    user_memory: v.user_memory,
    assistant_memory: v.assistant_memory,
    plan_approval: v.plan_mode !== "off" && v.plan_approval,
    task_memory: v.task_memory,
    browser: v.browser,
    browser_read_only: v.browser_read_only,
    // Doküman araması yokken kip anlamsız: varsayılan gider (backend de varsayılana indirir)
    retrieval_mode: v.tools.includes(RETRIEVAL_TOOL) ? v.retrieval_mode : DEFAULT_RETRIEVAL_MODE,
    voice: v.voice.enabled
      ? {
          voice: v.voice.voice,
          greeting: v.voice.greeting.trim(),
          interruptions: v.voice.interruptions,
          silence_s: v.voice.silence_s,
          max_minutes: v.voice.max_minutes,
          handoff: v.voice.handoff.trim(),
          filler: v.voice.filler,
          filler_after_s: v.voice.filler_after_s,
          silence_check: v.voice.silence_check,
          checklist: checklistItems(v.voice.checklist),
          ...(voiceEffort && { reasoning_effort: voiceEffort }),
        }
      : null,
    outcome: outcomeOf(v.outcome),
    api_write: writes.length > 0 ? v.api_write : "off",
    api_auto_tools: writes.length > 0 && v.api_write === "auto" ? v.api_auto_tools : [],
    delegates: v.delegates,
    stream: v.stream,
    temperature: v.temperature,
    output_format: v.output_format,
    // "Koruma kapalı" (KYR): profil gitmez (sunucu kapalıyken profili reddeder)
    guard_profile: (v.guard_enabled && v.guard_profile) || null,
    semantic_guard: v.semantic_guard,
    guard_enabled: v.guard_enabled,
    ...(Object.keys(values).length > 0 && { sampling: values }),
    ...(effort && { reasoning_effort: effort }),
  }
}
