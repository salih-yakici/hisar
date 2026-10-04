import { z } from "zod"

/** Backend AssistantCreateIn / AssistantUpdateIn ile hizalı. */
export const forkSchema = z.object({
  name: z.string().trim().min(1, "Asistana bir ad ver.").max(80, "En fazla 80 karakter."),
  collection_ids: z.array(z.string()).max(20, "En fazla 20 koleksiyon."),
})
export type ForkValues = z.infer<typeof forkSchema>

export const editorSchema = z.object({
  name: z.string().trim().min(1, "Asistana bir ad ver.").max(80, "En fazla 80 karakter."),
  description: z
    .string()
    .trim()
    .max(500, "En fazla 500 karakter.")
    .transform((v) => v || null),
  model: z.enum(["strong", "medium"]),
  system_prompt: z.string().trim().min(1, "Talimat boş olamaz.").max(8000, "En fazla 8000 karakter."),
  tools: z.array(z.string()).max(6, "En fazla 6 araç."),
  collection_ids: z.array(z.string()).max(20, "En fazla 20 koleksiyon."),
})
export type EditorInput = z.input<typeof editorSchema>
export type EditorValues = z.output<typeof editorSchema>

/** Adım adım asistan formu (1.10.4): oluşturma ve düzenleme aynı şema. */
export const wizardSchema = z.object({
  template_slug: z.string().min(1, "Bir şablon seç."),
  name: z.string().trim().min(1, "Asistana bir ad ver.").max(80, "En fazla 80 karakter."),
  description: z.string().trim().max(500, "En fazla 500 karakter."),
  collection_ids: z.array(z.string()).max(20, "En fazla 20 koleksiyon."),
  tools: z.array(z.string()).max(6, "En fazla 6 araç."),
  skills: z.array(z.string()).max(6, "En fazla 6 skill."),
  mcp: z.array(z.string()).max(5, "En fazla 5 bağlı sistem."),
  stream: z.boolean(),
  model: z.enum(["strong", "medium"]),
  temperature: z.number().min(0).max(1),
  output_format: z.enum(["markdown", "text"]),
  system_prompt: z.string().trim().min(1, "Talimat boş olamaz.").max(8000, "En fazla 8000 karakter."),
})
export type WizardValues = z.infer<typeof wizardSchema>

export const WIZARD_STEPS = [
  { id: "temel", label: "Temel", fields: ["template_slug", "name", "description"] },
  { id: "bilgi", label: "Bilgi tabanı", fields: ["collection_ids"] },
  { id: "yetenek", label: "Yetenekler", fields: ["tools", "skills", "mcp"] },
  { id: "davranis", label: "Davranış", fields: ["model", "temperature", "output_format", "system_prompt", "stream"] },
  { id: "koruma", label: "Koruma", fields: [] },
  { id: "dene", label: "Dene ve yayınla", fields: [] },
] as const satisfies readonly { id: string; label: string; fields: readonly (keyof WizardValues)[] }[]

export type WizardStepId = (typeof WIZARD_STEPS)[number]["id"]
