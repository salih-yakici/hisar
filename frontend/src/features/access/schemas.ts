/** Rol ve grup formları; backend Pydantic (`RoleCreateIn`, `RoleUpdateIn`, `GroupCreateIn`) ve docs/03 ile hizalı. */
import { z } from "zod"

import { GROUP_SEGMENT_PATTERN } from "@/lib/groups"
import { k } from "@/lib/i18n"
import { lowerTr } from "@/lib/format"
import { limitError } from "@/lib/form-errors"

/** Rol anahtarı ve grup segmentinin uzunluğu (desenlerle aynı). */
const ROLE_KEY_MAX = 40
const GROUP_SEGMENT_MAX = 41

/** docs/03: rol anahtarı `^[a-z0-9](?:[a-z0-9-]{0,38}[a-z0-9])?$`, değişmez. */
export const ROLE_KEY_PATTERN = /^[a-z0-9](?:[a-z0-9-]{0,38}[a-z0-9])?$/
export const DISPLAY_NAME_MAX = 80
export const DESCRIPTION_MAX = 300

export const roleSchema = z.object({
  key: z
    .string()
    .trim()
    .min(1, k("Rol anahtarını gir."))
    .regex(
      ROLE_KEY_PATTERN,
      limitError(k("Küçük harf, rakam ve - kullan (en çok {{max}} karakter, - ile başlayıp bitmez)."), ROLE_KEY_MAX)
    ),
  display_name: z
    .string()
    .trim()
    .min(1, k("Rolün adını gir."))
    .max(DISPLAY_NAME_MAX, limitError(k("Ad en çok {{max}} karakter olabilir."), DISPLAY_NAME_MAX)),
  description: z
    .string()
    .trim()
    .max(DESCRIPTION_MAX, limitError(k("Açıklama en çok {{max}} karakter olabilir."), DESCRIPTION_MAX)),
  permissions: z.array(z.string()).min(1, k("En az bir izin seç.")),
})

export type RoleFormValues = z.infer<typeof roleSchema>

export const groupSchema = z.object({
  name: z
    .string()
    .trim()
    .toLowerCase()
    .min(1, k("Grubun adını gir."))
    .regex(
      GROUP_SEGMENT_PATTERN,
      limitError(
        k("Küçük harf, rakam, - ve _ kullan (Türkçe karakter yok), en çok {{max}} karakter."),
        GROUP_SEGMENT_MAX
      )
    ),
})

export type GroupFormValues = z.infer<typeof groupSchema>

const TR: Record<string, string> = { ç: "c", ğ: "g", ı: "i", ö: "o", ş: "s", ü: "u", â: "a", î: "i", û: "u" }

/** Rol adından anahtar önerisi ("Finans Okur" → "finans-okur"); kullanıcı anahtarı elle değiştirebilir. */
export function suggestRoleKey(name: string): string {
  return [...lowerTr(name)]
    .map((c) => TR[c] ?? c)
    .join("")
    .normalize("NFKD")
    .replace(/\p{M}/gu, "")
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+/, "")
    .slice(0, 40)
    .replace(/-+$/, "")
}
