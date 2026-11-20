import { z } from "zod"

import { MAX_GROUPS, isGroupPath } from "@/lib/groups"
import { k } from "@/lib/i18n"

/** Kademe listesi: grup yolu biçimi ve en çok MAX_GROUPS (sunucu `resource_groups_max` ile ayrıca denetler). */
const levelGroups = z
  .array(z.string())
  .max(MAX_GROUPS, k("Bir listede en fazla 20 grup olabilir."))
  .refine((groups) => groups.every(isGroupPath), k("Grup yolu geçersiz; listeden seç."))

/** Backend CollectionCreateIn ile hizalı (ad 1–80, açıklama ≤ 500, dört kademe listesi YT3, API erişimi). */
export const collectionSchema = z.object({
  name: z.string().trim().min(1, k("Koleksiyona bir ad ver.")).max(80, k("En fazla 80 karakter.")),
  description: z
    .string()
    .trim()
    .max(500, k("En fazla 500 karakter."))
    .transform((v) => v || null),
  allowed_groups: levelGroups,
  view_groups: levelGroups,
  edit_groups: levelGroups,
  delete_groups: levelGroups,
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
