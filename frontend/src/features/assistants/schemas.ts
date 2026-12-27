import { z } from "zod"

import {
  definitionIOApi_writeValues,
  definitionIOOutput_formatValues,
  fieldTypeValues,
  planModeValues,
  retrievalModeValues,
} from "@/lib/api-types.gen"
import { k } from "@/lib/i18n"
import { limitError, rangeError } from "@/lib/form-errors"
import type { AvailableModel } from "@/lib/models/api"
import { reasoningField } from "@/lib/models/reasoning"
import { samplingField, samplingIssues, samplingParamsFor } from "@/lib/models/sampling"
import { TENANT_LIMITS_DEFAULT, type TenantLimits } from "@/lib/tenant-limits/defaults"
import { WORKFLOW_TEXT_MAX } from "./plan-mode"
import type { PlanMode } from "./types"
import { writableSystems } from "./write-connections"

/**
 * Asistan formları (backend AssistantCreateIn / AssistantUpdateIn ile hizalı). Kurum kısıtları (talimat, araç, skill,
 * bağlı sistem, alt asistan) `/tenants/me` limits'ten şema fabrikasına gelir (`…SchemaFor(limits)`); ürün sabitleri
 * aşağıda adlı alan parçaları (DZ5 adım 1).
 */
const NAME_MAX = 80
const DESCRIPTION_MAX = 500
const COLLECTIONS_MAX = 20
const TEXT_MAX = 300
const VOICE_ID_MAX = 40
const SILENCE = { min: 5, max: 120 } as const
const CALL_MINUTES = { min: 1, max: 30 } as const
const FILLER_AFTER = { min: 0, max: 10, step: 0.5 } as const
const CHECKLIST_ITEM_MAX = 200
const API_AUTO_TOOLS_MAX = 20
const TEMPERATURE_MAX = 1
const TOOL_CALLS = { min: 1, max: 64 } as const
export const KEEP_PCT = { min: 10, max: 60 } as const // özetten sonra kalan kısım, eşiğin yüzdesi (BOUNDS; BGD)

/** Ses kanalı kalite kontrol listesinin en çok maddesi (backend VoiceChannel ile aynı). */
export const CHECKLIST_MAX = 10

const nameField = z
  .string()
  .trim()
  .min(1, k("Asistana bir ad ver."))
  .max(NAME_MAX, limitError(k("En fazla {{max}} karakter."), NAME_MAX))
const descriptionField = z
  .string()
  .trim()
  .max(DESCRIPTION_MAX, limitError(k("En fazla {{max}} karakter."), DESCRIPTION_MAX))
const collectionsField = z
  .array(z.string())
  .max(COLLECTIONS_MAX, limitError(k("En fazla {{max}} koleksiyon."), COLLECTIONS_MAX))
const textField = z.string().max(TEXT_MAX, limitError(k("En fazla {{max}} karakter."), TEXT_MAX))
const promptField = (max: number) =>
  z
    .string()
    .trim()
    .min(1, k("Talimat boş olamaz."))
    .max(max, limitError(k("En fazla {{max}} karakter."), max))
const toolsField = (max: number) => z.array(z.string()).max(max, limitError(k("En fazla {{max}} araç."), max))
const rangeField = (key: string, { min, max }: { min: number; max: number }) =>
  z
    .number(rangeError(key, min, max))
    .min(min, rangeError(key, min, max))
    .max(max, rangeError(key, min, max))

export const forkSchema = z.object({ name: nameField, collection_ids: collectionsField })
export type ForkValues = z.infer<typeof forkSchema>

/** Düzenleme formu (kurumun talimat ve araç sınırıyla). */
export const assistantSchemaFor = (limits: TenantLimits) =>
  z.object({
    name: nameField,
    description: descriptionField.transform((v) => v || null),
    model: z.string().min(1),
    system_prompt: promptField(limits.assistant_prompt_max_chars),
    tools: toolsField(limits.tools_per_assistant),
    collection_ids: collectionsField,
  })
export const editorSchema = assistantSchemaFor(TENANT_LIMITS_DEFAULT)
export type EditorInput = z.input<typeof editorSchema>
export type EditorValues = z.output<typeof editorSchema>

const SILENCE_MSG = k("{{min}} ile {{max}} arasında bir sayı yaz.")
const FILLER_MSG = k("{{min}} ile {{max}} arasında, 0,5'lik adımla bir sayı yaz.")
const intRange = (r: { min: number; max: number }) =>
  rangeField(SILENCE_MSG, r).int(rangeError(SILENCE_MSG, r.min, r.max))

/**
 * Görüşme sonucu şeması (GS, ADR-100): kurallar sunucunun `OutcomeSchema.validated()` kurallarıyla aynı (studio
 * `contract/outcome.py`); sayılar formda metin (boş = yok), virgül de kabul.
 */
export const OUTCOME_FIELDS_MAX = 20
const OUTCOME = {
  key: /^[a-z][a-z0-9_]{0,39}$/,
  name: /^[a-z0-9][a-z0-9-]{1,48}[a-z0-9]$/,
  hour: /^([01]\d|2[0-3]):[0-5]\d$/,
  currency: /^[A-Z]{3}$/,
  descriptionMax: 200,
  textMax: 500,
  choices: { min: 2, max: 20, each: 40 },
  days: 366,
  number: 10 ** 12,
} as const
export const OUTCOME_CHOICE_LIMITS = { min: OUTCOME.choices.min, max: OUTCOME.choices.max } as const
export type OutcomeFieldType = (typeof fieldTypeValues)[number]
/** Kayıt koşulu bağlanabilen türler (sunucu: seçim, evet/hayır, tam sayı). */
export const OUTCOME_WHEN_TYPES: readonly OutcomeFieldType[] = ["choice", "boolean", "integer"]

/** Formdaki sayı metni → sayı; boş → undefined; sayı değilse NaN. */
export function outcomeNumber(text: string): number | undefined {
  const t = text.trim().replace(",", ".")
  return t === "" ? undefined : Number(t)
}

/** Sunucunun metin sadeleştirmesi: NFC, boşluklar teke iner, uçlar kırpılır. */
const outcomeText = (text: string) => text.normalize("NFC").split(/\s+/).filter(Boolean).join(" ")

/** Seçim alanının değerleri: satır başına bir değer, boşluklar sadeleşir, tekrar ve boş satır atlanır. */
export function outcomeChoices(text: string): string[] {
  return [...new Set(text.split("\n").map(outcomeText))].filter(Boolean)
}

const outcomeFieldForm = z.object({
  key: z.string(),
  type: z.enum(fieldTypeValues),
  description: z.string(),
  min: z.string(),
  max: z.string(),
  choices: z.string(),
  max_length: z.string(),
  min_days: z.string(),
  max_days: z.string(),
  hours_start: z.string(),
  hours_end: z.string(),
  currency: z.string(),
})
export type OutcomeFieldValues = z.infer<typeof outcomeFieldForm>

type Issue = (path: (string | number)[], message: string) => void

function checkRange(f: OutcomeFieldValues, i: number, issue: Issue, integer: boolean) {
  const low = outcomeNumber(f.min)
  const high = outcomeNumber(f.max)
  for (const [name, v] of [
    ["min", low],
    ["max", high],
  ] as const) {
    if (v === undefined) continue
    if (Number.isNaN(v) || Math.abs(v) > OUTCOME.number) issue(["fields", i, name], k("Bir sayı yaz."))
    else if (integer && !Number.isInteger(v)) issue(["fields", i, name], k("Tam sayı yaz."))
  }
  if (low !== undefined && high !== undefined && low > high)
    issue(["fields", i, "max"], k("En büyük değer en küçükten küçük olamaz."))
}

function checkDays(f: OutcomeFieldValues, i: number, issue: Issue) {
  const low = outcomeNumber(f.min_days)
  const high = outcomeNumber(f.max_days)
  for (const [name, v] of [
    ["min_days", low],
    ["max_days", high],
  ] as const) {
    if (v !== undefined && (!Number.isInteger(v) || Math.abs(v) > OUTCOME.days))
      issue(
        ["fields", i, name],
        rangeError(
          k("Görüşme gününe göre {{min}} ile {{max}} arasında bir gün sayısı yaz."),
          -OUTCOME.days,
          OUTCOME.days
        ).error()
      )
  }
  if (low !== undefined && high !== undefined && low > high)
    issue(["fields", i, "max_days"], k("Bitiş başlangıçtan önce olamaz."))
}

function checkField(f: OutcomeFieldValues, i: number, issue: Issue) {
  if (!OUTCOME.key.test(f.key.trim()))
    issue(["fields", i, "key"], k("Küçük harfle başla; küçük harf, rakam ve alt çizgi kullan."))
  if (outcomeText(f.description).length > OUTCOME.descriptionMax)
    issue(["fields", i, "description"], limitError(k("En fazla {{max}} karakter."), OUTCOME.descriptionMax).error())
  if (f.type === "integer" || f.type === "money") checkRange(f, i, issue, f.type === "integer")
  if (f.type === "money" && f.currency.trim() !== "" && !OUTCOME.currency.test(f.currency.trim()))
    issue(["fields", i, "currency"], k("Para birimini üç büyük harfle yaz (ör. TRY)."))
  if (f.type === "choice") {
    const values = outcomeChoices(f.choices)
    const { min, max, each } = OUTCOME.choices
    if (values.length < min || values.length > max)
      issue(
        ["fields", i, "choices"],
        rangeError(k("Satır başına bir seçenek yaz: {{min}} ile {{max}} seçenek."), min, max).error()
      )
    else if (values.some((v) => v.length > each))
      issue(["fields", i, "choices"], limitError(k("Her seçenek en fazla {{max}} karakter."), each).error())
  }
  if (f.type === "text") {
    const limit = outcomeNumber(f.max_length)
    if (limit !== undefined && (!Number.isInteger(limit) || limit < 1 || limit > OUTCOME.textMax))
      issue(["fields", i, "max_length"], rangeError(SILENCE_MSG, 1, OUTCOME.textMax).error())
  }
  if (f.type === "date" || f.type === "datetime") checkDays(f, i, issue)
  if (f.type === "datetime" && (f.hours_start || f.hours_end)) {
    const ok = OUTCOME.hour.test(f.hours_start) && OUTCOME.hour.test(f.hours_end) && f.hours_start < f.hours_end
    if (!ok) issue(["fields", i, "hours_end"], k("Mesai saatlerini SS:DD yaz; başlangıç bitişten önce."))
  }
}

/** Tam sayı koşul değeri: sunucu gibi alanın aralığında olmalı (`_integer_value`). */
const integerFits = (v: number | undefined, f: OutcomeFieldValues) =>
  v !== undefined && Number.isInteger(v) && !(v < (outcomeNumber(f.min) ?? v)) && !(v > (outcomeNumber(f.max) ?? v))

export const outcomeForm = z
  .object({
    enabled: z.boolean(),
    name: z.string(),
    fields: z.array(outcomeFieldForm),
    when_field: z.string(), // "" = koşulsuz
    when_equals: z.string(),
  })
  .superRefine((v, ctx) => {
    const issue: Issue = (path, message) => ctx.addIssue({ code: "custom", path, message })
    if (!v.enabled && v.fields.length === 0) return // kapalı ve boş: tanıma gitmez
    if (!OUTCOME.name.test(v.name.trim()))
      issue(["name"], k("Şema adı: küçük harf, rakam ve tire; ör. memnuniyet-anketi."))
    if (v.fields.length < 1 || v.fields.length > OUTCOME_FIELDS_MAX)
      issue(["fields"], rangeError(k("{{min}} ile {{max}} arasında alan ekle."), 1, OUTCOME_FIELDS_MAX).error())
    v.fields.forEach((f, i) => checkField(f, i, issue))
    const keys = v.fields.map((f) => f.key.trim())
    keys.forEach((key, i) => {
      if (key && keys.indexOf(key) !== i) issue(["fields", i, "key"], k("Bu alan adı zaten var."))
    })
    if (!v.when_field) return
    const target = v.fields.find((f) => f.key.trim() === v.when_field)
    if (!target || !OUTCOME_WHEN_TYPES.includes(target.type)) {
      issue(["when_field"], k("Kayıt koşulu seçim, evet/hayır ya da tam sayı alanına bağlanır."))
      return
    }
    const fits =
      target.type === "choice"
        ? outcomeChoices(target.choices).includes(v.when_equals)
        : target.type === "boolean"
          ? v.when_equals === "true" || v.when_equals === "false"
          : integerFits(outcomeNumber(v.when_equals), target)
    if (!fits) issue(["when_equals"], k("Koşulun değerini alanın değerlerinden seç."))
  })
export type OutcomeValues = z.infer<typeof outcomeForm>

/** Adım adım asistan formu (1.10.4): oluşturma ve düzenleme aynı şema; seçim sınırları kurumdan (sunucuyla aynı). */
const wizardFieldsFor = (limits: TenantLimits) =>
  z.object({
    template_slug: z.string(), // "" = boş asistan (şablonsuz)
    name: nameField,
    description: descriptionField,
    collection_ids: collectionsField,
    tools: toolsField(limits.tools_per_assistant),
    skills: z
      .array(z.string())
      .max(limits.skills_per_assistant, limitError(k("En fazla {{max}} skill."), limits.skills_per_assistant)),
    mcp: z
      .array(z.string())
      .max(limits.mcp_per_assistant, limitError(k("En fazla {{max}} bağlı sistem."), limits.mcp_per_assistant)),
    mcp_write: z.boolean(), // onaylı yazma (ADR-040)
    mcp_write_connections: z.array(z.string()).nullable(), // yazmaya açık sistemler (ARC); null = eski, hepsi
    code_exec: z.boolean(), // kod çalıştırma, sandbox (ADR-042)
    code_network: z.boolean(), // sandbox'tan kurumun izin listesine HTTPS (ADR-053)
    plan_mode: z.enum(planModeValues), // plan modu (PY K12): Kapalı / Gerektiğinde / Her zaman
    workflow: z.array(z.object({ text: z.string(), required: z.boolean() })), // iş akışı (PY K2); `workflowIssues`
    user_memory: z.boolean(), // kullanıcı belleği (AM5)
    assistant_memory: z.boolean(), // asistan belleği, onay kartıyla (AM5)
    subtasks: z.boolean(), // işi skill kapsamlı alt görevlere böl (AM3)
    plan_approval: z.boolean(), // ilk plan kullanıcı onayına düşer (AM3)
    task_memory: z.boolean(), // otonom görevde görev belleği (OT O4)
    browser: z.boolean(), // web tarayıcısı (TA, ADR-078)
    browser_read_only: z.boolean(), // tarayıcıda yalnızca adres açma ve okuma
    retrieval_mode: z.enum(retrievalModeValues), // doküman araması kipi (RM)
    // Ses kanalı (SES S6, ADR-089); kapalıyken tanıma gitmez
    outcome: outcomeForm, // görüşme sonucu şeması (GS, ADR-100); ses kartının altında
    voice: z.object({
      enabled: z.boolean(),
      voice: z.string().min(1).max(VOICE_ID_MAX),
      greeting: textField,
      interruptions: z.boolean(),
      silence_s: intRange(SILENCE),
      max_minutes: intRange(CALL_MINUTES),
      handoff: textField,
      filler: z.boolean(), // beklerken ara cümle (bekleme ifadeleri)
      // araç başlayınca ara cümle bu süre içinde cevap gelmezse (0–10 sn, 0,5 adım)
      filler_after_s: rangeField(FILLER_MSG, FILLER_AFTER).multipleOf(
        FILLER_AFTER.step,
        rangeError(FILLER_MSG, FILLER_AFTER.min, FILLER_AFTER.max)
      ),
      silence_check: z.boolean(), // sessizlikte önce sor, sürerse vedalaşıp kapat
      // Kalite kontrol listesi (S6b): satır başına bir madde; görüşme analizinde madde madde değerlendirilir
      checklist: z
        .string()
        .refine(
          (v) => checklistItems(v).length <= CHECKLIST_MAX,
          limitError(k("En çok {{max}} madde yaz (satır başına bir madde)."), CHECKLIST_MAX)
        )
        .refine(
          (v) => checklistItems(v).every((x) => x.length <= CHECKLIST_ITEM_MAX),
          limitError(k("Her madde en fazla {{max}} karakter."), CHECKLIST_ITEM_MAX)
        ),
      reasoning_effort: reasoningField, // seste düşünme (RE); "" = model varsayılanı, Kapalı başlar (K1)
    }),
    api_write: z.enum(definitionIOApi_writeValues), // API'de yazma (ADR-046)
    api_auto_tools: z.array(z.string()).max(API_AUTO_TOOLS_MAX),
    // Alt asistanlar (ADR-047, ADR-054): kurumun yayınlanmış başka asistanları; en çok iki seviye, yazma onaylı
    delegates: z
      .array(z.object({ assistant: z.string(), when: textField.trim().min(1, k("Ne zaman sorulacağını yaz.")) }))
      .max(
        limits.delegates_per_assistant,
        limitError(k("En fazla {{max}} alt asistan."), limits.delegates_per_assistant)
      ),
    stream: z.boolean(),
    model: z.string().min(1),
    temperature: z.number().min(0).max(TEMPERATURE_MAX),
    max_tool_calls: intRange(TOOL_CALLS),
    context_keep_pct: intRange(KEEP_PCT).nullable(), // boş = kurum ayarı; değer kurumunkinin yerine geçer (BGD K2)
    output_format: z.enum(definitionIOOutput_formatValues),
    system_prompt: promptField(limits.assistant_prompt_max_chars),
    // Düşünme seviyesi (RE): seçenekler rolün modelinden; "" = model varsayılanı, gönderilmez
    reasoning_effort: reasoningField,
    sampling: samplingField, // gelişmiş model ayarları (MAY); boş alan modele gitmez (K2)
    guard_profile: z.string(), // koruma profili (KS); "" = kurum varsayılanı
    semantic_guard: z.boolean(), // anlamsal denetim (KS K1); taban zorluyorsa kapatılamaz
    guard_enabled: z.boolean(), // false = "Koruma kapalı" (KYR): profil kuralları yok, taban kalır; profil boş
  })
const OFF = k("Koruma kapalı asistanda profil seçilemez.")
const NO_AUTO_TOOL = k("En az bir araç seç ya da Onaylı'ya geç.")
type PlanIssue = { path: (string | number)[]; message: string }
/** İş akışı (PY K2; sunucunun `clean_plan` kuralları): yalnızca plan modu açıkken denetlenir (kapalıyken tanıma gitmez,
 * satırlar formda saklanır); satır boş olamaz, en çok `WORKFLOW_TEXT_MAX` karakter, satır sayısı kurumun
 * `plan_steps_per_run` kısıtı. */
type PlanFields = { plan_mode: PlanMode; workflow: readonly { text: string; required: boolean }[] }
export function workflowIssues(v: PlanFields, max: number): PlanIssue[] {
  if (v.plan_mode === "off") return []
  const rows = v.workflow.flatMap((row, i): PlanIssue[] => {
    const text = row.text.trim()
    if (!text) return [{ path: ["workflow", i, "text"], message: k("Satırı yaz ya da sil.") }]
    if (text.length <= WORKFLOW_TEXT_MAX) return []
    const message = limitError(k("En fazla {{max}} karakter."), WORKFLOW_TEXT_MAX).error()
    return [{ path: ["workflow", i, "text"], message }]
  })
  if (v.workflow.length <= max) return rows
  return [...rows, { path: ["workflow"], message: limitError(k("En fazla {{max}} satır."), max).error() }]
}
/** Gelişmiş alanların aralığı seçili modelden (`models`; liste yüklenmediyse yalnızca sayı denetimi, MAY); "Koruma
 * kapalı"da profil boş (KYR, sunucuyla aynı kural). */
export const wizardSchemaFor = (limits: TenantLimits, models?: readonly AvailableModel[]) =>
  wizardFieldsFor(limits).superRefine(
    (v, ctx) => {
      for (const { name, message } of samplingIssues(v.sampling, samplingParamsFor(models, v.model) ?? []))
        ctx.addIssue({ code: "custom", path: ["sampling", name], message })
      if (!v.guard_enabled && v.guard_profile) ctx.addIssue({ code: "custom", path: ["guard_profile"], message: OFF })
      // Sunucu da boş listeyi reddeder; yazma kapalıysa kip tanıma gitmez
      if (v.api_write === "auto" && !v.api_auto_tools.length && writableSystems(v).length)
        ctx.addIssue({ code: "custom", path: ["api_auto_tools"], message: NO_AUTO_TOOL })
      for (const { path, message } of workflowIssues(v, limits.plan_steps_per_run))
        ctx.addIssue({ code: "custom", path, message })
    },
    // Başka adımdaki hata (ör. boş ad) Gelişmiş denetimini atlatmasın: yalnızca model ve sampling geçerliyse koşar
    { when: (p) => !p.issues.some((i) => i.path?.[0] === "model" || i.path?.[0] === "sampling") }
  )
/** Varsayılan kısıtlarla şema: alan adları, adımlar ve tip (sınır her çizimde kurumdan, `wizardSchemaFor`). */
export const wizardSchema = wizardSchemaFor(TENANT_LIMITS_DEFAULT)
export type WizardValues = z.infer<typeof wizardSchema>

/** Kontrol listesi metni → maddeler: satır başına bir madde, boş satır atlanır. */
export function checklistItems(text: string): string[] {
  return text
    .split("\n")
    .map((x) => x.trim())
    .filter(Boolean)
}
