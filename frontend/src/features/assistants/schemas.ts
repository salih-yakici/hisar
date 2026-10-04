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
