import { z } from "zod"

import { isGroupPath } from "@/lib/groups"
import { k, translate } from "@/lib/i18n"
import { TENANT_LIMITS_DEFAULT } from "@/lib/tenant-limits/defaults"
import { limitError } from "@/lib/form-errors"

/** Ad ve açıklama sınırı (backend CollectionCreateIn ile aynı). */
const NAME_MAX = 80
const DESCRIPTION_MAX = 500

/** Kademe listesi: grup yolu biçimi ve en çok kurumun `resource_groups_max` kısıtı (sunucu da uygular). */
const levelGroups = (max: number) =>
  z
    .array(z.string())
    .max(max, translate("Bir listede en fazla {{n}} grup olabilir.", { n: max }))
    .refine((groups) => groups.every(isGroupPath), k("Grup yolu geçersiz; listeden seç."))

/** Backend CollectionCreateIn ile hizalı (ad 1–80, açıklama ≤ 500, dört kademe listesi YT3, API erişimi). */
export const collectionSchemaFor = (groupsMax: number) =>
  z.object({
    name: z
      .string()
      .trim()
      .min(1, k("Koleksiyona bir ad ver."))
      .max(NAME_MAX, limitError(k("En fazla {{max}} karakter."), NAME_MAX)),
    description: z
      .string()
      .trim()
      .max(DESCRIPTION_MAX, limitError(k("En fazla {{max}} karakter."), DESCRIPTION_MAX))
      .transform((v) => v || null),
    allowed_groups: levelGroups(groupsMax),
    view_groups: levelGroups(groupsMax),
    edit_groups: levelGroups(groupsMax),
    delete_groups: levelGroups(groupsMax),
    api_access: z.boolean(),
  })

/** Varsayılan sınırla şema (tip ve testler); form kurumun sınırıyla `collectionSchemaFor` kullanır. */
export const collectionSchema = collectionSchemaFor(TENANT_LIMITS_DEFAULT.resource_groups_max)

export type CollectionFormInput = z.input<typeof collectionSchema>
export type CollectionFormValues = z.output<typeof collectionSchema>

/** İstemci ön denetimi (sunucu yine denetler): yalnızca kullanıcıya hızlı geri bildirim. */
export const ACCEPTED_EXTENSIONS = [".pdf", ".docx", ".xlsx", ".pptx", ".html", ".htm", ".md", ".markdown", ".txt"]
export const ACCEPT_ATTRIBUTE = ACCEPTED_EXTENSIONS.join(",")

export function isAcceptedFile(name: string): boolean {
  const lower = name.toLowerCase()
  return ACCEPTED_EXTENSIONS.some((ext) => lower.endsWith(ext))
}
