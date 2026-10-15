import { z } from "zod"

import { groupsField } from "@/lib/groups"
import { k } from "@/lib/i18n"

/** Backend CollectionCreateIn ile hizalı (ad 1–80, açıklama ≤ 500, gruplar kullanıcılarla aynı kural, API erişimi). */
export const collectionSchema = z.object({
  name: z.string().trim().min(1, k("Koleksiyona bir ad ver.")).max(80, k("En fazla 80 karakter.")),
  description: z
    .string()
    .trim()
    .max(500, k("En fazla 500 karakter."))
    .transform((v) => v || null),
  allowed_groups: groupsField,
  api_access: z.boolean(),
})

export type CollectionFormInput = z.input<typeof collectionSchema>
export type CollectionFormValues = z.output<typeof collectionSchema>

/** İstemci ön denetimi (sunucu yine denetler): yalnızca kullanıcıya hızlı geri bildirim. */
export const ACCEPTED_EXTENSIONS = [".pdf", ".docx", ".xlsx", ".pptx", ".html", ".htm", ".md", ".markdown", ".txt"]
export const ACCEPT_ATTRIBUTE = ACCEPTED_EXTENSIONS.join(",")

export function isAcceptedFile(name: string): boolean {
  const lower = name.toLowerCase()
  return ACCEPTED_EXTENSIONS.some((ext) => lower.endsWith(ext))
}
