import { z } from "zod"

import { k, translate } from "@/lib/i18n"
import { formatNumber } from "@/lib/format"
import { GROUP_PATTERN, MAX_GROUPS, parseGroups } from "@/lib/groups"

/** Talimat sınırının varsayılanı; kurumun değeri /tenants/me limits.assistant_prompt_max_chars (sunucu da uygular). */
export const PROMPT_MAX_DEFAULT = 20000
const promptField = (max: number) =>
  z
    .string()
    .trim()
    .min(1, k("Talimat boş olamaz."))
    .max(max, translate("En fazla {{max}} karakter.", { max: formatNumber(max) }))

/** Backend AssistantCreateIn / AssistantUpdateIn ile hizalı. */
export const forkSchema = z.object({
  name: z.string().trim().min(1, k("Asistana bir ad ver.")).max(80, k("En fazla 80 karakter.")),
  collection_ids: z.array(z.string()).max(20, k("En fazla 20 koleksiyon.")),
})
export type ForkValues = z.infer<typeof forkSchema>

export const editorSchema = z.object({
  name: z.string().trim().min(1, k("Asistana bir ad ver.")).max(80, k("En fazla 80 karakter.")),
  description: z
    .string()
    .trim()
    .max(500, k("En fazla 500 karakter."))
    .transform((v) => v || null),
  model: z.string().min(1),
  system_prompt: promptField(PROMPT_MAX_DEFAULT),
  tools: z.array(z.string()).max(6, k("En fazla 6 araç.")),
  collection_ids: z.array(z.string()).max(20, k("En fazla 20 koleksiyon.")),
})
export type EditorInput = z.input<typeof editorSchema>
export type EditorValues = z.output<typeof editorSchema>

/** Adım adım asistan formu (1.10.4): oluşturma ve düzenleme aynı şema. */
export const wizardSchema = z.object({
  template_slug: z.string(), // "" = boş asistan (şablonsuz)
  name: z.string().trim().min(1, k("Asistana bir ad ver.")).max(80, k("En fazla 80 karakter.")),
  description: z.string().trim().max(500, k("En fazla 500 karakter.")),
  // Kimler kullanabilir (AY): virgüllü metin, kaydederken listeye çevrilir (koleksiyon grup kuralı)
  allowed_groups: z.string().superRefine((text, ctx) => {
    const groups = parseGroups(text)
    const bad = groups.find((g) => !GROUP_PATTERN.test(g))
    if (bad)
      ctx.addIssue({
        code: "custom",
        message: translate(
          "“{{bad}}” geçersiz: küçük harf, rakam, - ve _ kullan (Türkçe karakter yok), en fazla 41 karakter.",
          { bad }
        ),
      })
    else if (groups.length > MAX_GROUPS)
      ctx.addIssue({ code: "custom", message: translate("En fazla {{n}} grup.", { n: MAX_GROUPS }) })
  }),
  collection_ids: z.array(z.string()).max(20, k("En fazla 20 koleksiyon.")),
  tools: z.array(z.string()).max(6, k("En fazla 6 araç.")),
  skills: z.array(z.string()).max(100, k("En fazla 100 skill.")), // kurumun sınırı sunucuda (skills_per_assistant)
  mcp: z.array(z.string()).max(100, k("En fazla 100 bağlı sistem.")), // kurumun sınırı sunucuda (mcp_per_assistant)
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
  // Ses kanalı (SES S6, ADR-089); kapalıyken tanıma gitmez
  voice: z.object({
    enabled: z.boolean(),
    voice: z.string().min(1).max(40),
    greeting: z.string().max(300, k("En fazla 300 karakter.")),
    interruptions: z.boolean(),
    silence_s: z
      .number({ message: k("5 ile 120 arasında bir sayı yaz.") })
      .int(k("5 ile 120 arasında bir sayı yaz."))
      .min(5, k("5 ile 120 arasında bir sayı yaz."))
      .max(120, k("5 ile 120 arasında bir sayı yaz.")),
    max_minutes: z
      .number({ message: k("1 ile 30 arasında bir sayı yaz.") })
      .int(k("1 ile 30 arasında bir sayı yaz."))
      .min(1, k("1 ile 30 arasında bir sayı yaz."))
      .max(30, k("1 ile 30 arasında bir sayı yaz.")),
    handoff: z.string().max(300, k("En fazla 300 karakter.")),
    filler: z.boolean(), // beklerken ara cümle (bekleme ifadeleri)
    // araç başlayınca ara cümle bu süre içinde cevap gelmezse (0–10 sn, 0,5 adım)
    filler_after_s: z
      .number({ message: k("0 ile 10 arasında, 0,5'lik adımla bir sayı yaz.") })
      .min(0, k("0 ile 10 arasında, 0,5'lik adımla bir sayı yaz."))
      .max(10, k("0 ile 10 arasında, 0,5'lik adımla bir sayı yaz."))
      .multipleOf(0.5, k("0 ile 10 arasında, 0,5'lik adımla bir sayı yaz.")),
    silence_check: z.boolean(), // sessizlikte önce sor, sürerse vedalaşıp kapat
    // Kalite kontrol listesi (S6b): satır başına bir madde; görüşme analizinde madde madde değerlendirilir
    checklist: z
      .string()
      .refine((v) => checklistItems(v).length <= 10, k("En çok 10 madde yaz (satır başına bir madde)."))
      .refine((v) => checklistItems(v).every((x) => x.length <= 200), k("Her madde en fazla 200 karakter.")),
  }),
  api_write: z.enum(["off", "approve", "auto"]), // API'de yazma (ADR-046)
  api_auto_tools: z.array(z.string()).max(20),
  // Alt asistanlar (ADR-047, ADR-054): kurumun yayınlanmış başka asistanları; en çok iki seviye, yazma onaylı
  delegates: z
    .array(
      z.object({
        assistant: z.string(),
        when: z.string().trim().min(1, k("Ne zaman sorulacağını yaz.")).max(300, k("En fazla 300 karakter.")),
      })
    )
    .max(3, k("En fazla 3 alt asistan.")),
  stream: z.boolean(),
  model: z.string().min(1),
  temperature: z.number().min(0).max(1),
  max_tool_calls: z
    .number({ message: k("1 ile 64 arasında bir sayı yaz.") })
    .int(k("1 ile 64 arasında bir sayı yaz."))
    .min(1, k("1 ile 64 arasında bir sayı yaz."))
    .max(64, k("1 ile 64 arasında bir sayı yaz.")),
  output_format: z.enum(["markdown", "text"]),
  system_prompt: promptField(PROMPT_MAX_DEFAULT),
})
export type WizardValues = z.infer<typeof wizardSchema>

/** Kurumun talimat sınırıyla sihirbaz şeması. */
export const wizardSchemaFor = (promptMax: number) => wizardSchema.extend({ system_prompt: promptField(promptMax) })

export const WIZARD_STEPS = [
  { id: "basics", label: k("Temel"), fields: ["template_slug", "name", "description", "allowed_groups"] },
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
}

/** Kontrol listesi metni → maddeler: satır başına bir madde, boş satır atlanır. */
export function checklistItems(text: string): string[] {
  return text
    .split("\n")
    .map((x) => x.trim())
    .filter(Boolean)
}
