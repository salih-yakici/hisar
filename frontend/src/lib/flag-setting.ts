/** Kurumun açık / kapalı anahtarı ve isteğe bağlı gerekçesi: sunum hazırlama (GY 9c, `PresentationsSettingIn`) ve
 * sohbette resim (GR, `ImageInputSettingIn`); ikisinde de gerekçe en çok 300 karakter, denetim kaydına yazılır. */
import { z } from "zod"

import { limitError } from "@/lib/form-errors"
import { k } from "@/lib/i18n"

/** Backend `reason: str | None = Field(max_length=300)`. */
const REASON_MAX = 300

export const flagSettingSchema = z.object({
  allowed: z.boolean(),
  reason: z
    .string()
    .trim()
    .max(REASON_MAX, limitError(k("En fazla {{max}} karakter."), REASON_MAX)),
})

export type FlagSettingValues = z.output<typeof flagSettingSchema>
export type FlagSettingBody = { allowed: boolean; reason?: string }

/** Boş gerekçe gönderilmez (sunucu "kurum ayarı" yazar). */
export const toFlagSettingBody = ({ allowed, reason }: FlagSettingValues): FlagSettingBody =>
  reason ? { allowed, reason } : { allowed }
