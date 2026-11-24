import { z } from "zod"

import { definitionIOApi_writeValues, definitionIOOutput_formatValues, retrievalModeValues } from "@/lib/api-types.gen"
import { k } from "@/lib/i18n"
import { DEFAULT_VOICE } from "@/lib/voice"
import { limitError, rangeError } from "@/lib/form-errors"
import { TENANT_LIMITS_DEFAULT, type TenantLimits } from "@/lib/tenant-limits/defaults"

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

/** Adım adım asistan formu (1.10.4): oluşturma ve düzenleme aynı şema; seçim sınırları kurumdan (sunucuyla aynı). */
export const wizardSchemaFor = (limits: TenantLimits) =>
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
    code_exec: z.boolean(), // kod çalıştırma, sandbox (ADR-042)
    code_network: z.boolean(), // sandbox'tan kurumun izin listesine HTTPS (ADR-053)
    planning: z.boolean(), // otonom görevde uzun işte plan (OT O4)
    user_memory: z.boolean(), // kullanıcı belleği (AM5)
    assistant_memory: z.boolean(), // asistan belleği, onay kartıyla (AM5)
    subtasks: z.boolean(), // işi skill kapsamlı alt görevlere böl (AM3)
    plan_approval: z.boolean(), // ilk plan kullanıcı onayına düşer (AM3)
    task_memory: z.boolean(), // otonom görevde görev belleği (OT O4)
    browser: z.boolean(), // web tarayıcısı (TA, ADR-078)
    browser_read_only: z.boolean(), // tarayıcıda yalnızca adres açma ve okuma
    retrieval_mode: z.enum(retrievalModeValues), // doküman araması kipi (RM)
    // Ses kanalı (SES S6, ADR-089); kapalıyken tanıma gitmez
    voice: z.object({
      enabled: z.boolean(),
      voice: z.string().min(1).max(VOICE_ID_MAX),
      greeting: textField,
      interruptions: z.boolean(),
      silence_s: rangeField(SILENCE_MSG, SILENCE).int(rangeError(SILENCE_MSG, SILENCE.min, SILENCE.max)),
      max_minutes: rangeField(SILENCE_MSG, CALL_MINUTES).int(
        rangeError(SILENCE_MSG, CALL_MINUTES.min, CALL_MINUTES.max)
      ),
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
    max_tool_calls: rangeField(SILENCE_MSG, TOOL_CALLS).int(rangeError(SILENCE_MSG, TOOL_CALLS.min, TOOL_CALLS.max)),
    output_format: z.enum(definitionIOOutput_formatValues),
    system_prompt: promptField(limits.assistant_prompt_max_chars),
  })
/** Varsayılan kısıtlarla şema: alan adları, adımlar ve tip (sınır her çizimde kurumdan, `wizardSchemaFor`). */
export const wizardSchema = wizardSchemaFor(TENANT_LIMITS_DEFAULT)
export type WizardValues = z.infer<typeof wizardSchema>

export const WIZARD_STEPS = [
  { id: "basics", label: k("Temel"), fields: ["template_slug", "name", "description"] },
  { id: "knowledge", label: k("Bilgi tabanı"), fields: ["collection_ids"] },
  {
    id: "capabilities",
    label: k("Yetenekler"),
    fields: [
      "tools",
      "skills",
      "mcp",
      "mcp_write",
      "code_exec",
      "code_network",
      "planning",
      "subtasks",
      "user_memory",
      "assistant_memory",
      "plan_approval",
      "task_memory",
      "browser",
      "browser_read_only",
      "retrieval_mode",
      "voice",
      "api_write",
      "api_auto_tools",
      "delegates",
    ],
  },
  {
    id: "behavior",
    label: k("Davranış"),
    fields: ["model", "temperature", "max_tool_calls", "output_format", "system_prompt", "stream"],
  },
  { id: "guard", label: k("Koruma"), fields: [] },
  { id: "try", label: k("Dene ve yayınla"), fields: [] },
] as const satisfies readonly { id: string; label: string; fields: readonly (keyof WizardValues)[] }[]

export type WizardStepId = (typeof WIZARD_STEPS)[number]["id"]

/** Ses kanalı kapalıyken formun başlangıç değeri (backend `VoiceChannel` varsayılanları). */
export const VOICE_OFF: WizardValues["voice"] = {
  enabled: false,
  voice: DEFAULT_VOICE,
  greeting: "",
  interruptions: true,
  silence_s: 20,
  max_minutes: 10,
  handoff: "",
  filler: true,
  filler_after_s: 2,
  silence_check: true,
  checklist: "",
}

/** Kontrol listesi metni → maddeler: satır başına bir madde, boş satır atlanır. */
export function checklistItems(text: string): string[] {
  return text
    .split("\n")
    .map((x) => x.trim())
    .filter(Boolean)
}
