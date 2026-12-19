import { z } from "zod"

import { limitError } from "@/lib/form-errors"
import { k } from "@/lib/i18n"

/** Şablon adı: backend `PresentationTemplatePatch.name` (1–120). */
const NAME_MAX = 120

export const renameSchema = z.object({
  name: z
    .string()
    .trim()
    .min(1, k("Şablona bir ad ver."))
    .max(NAME_MAX, limitError(k("En fazla {{max}} karakter."), NAME_MAX)),
})

export type RenameValues = z.infer<typeof renameSchema>

/** Kurum sunum anahtarının gerekçesi: backend `PresentationsSettingIn.reason` (en çok 300, isteğe bağlı). */
const REASON_MAX = 300

export const presentationsSettingSchema = z.object({
  allowed: z.boolean(),
  reason: z
    .string()
    .trim()
    .max(REASON_MAX, limitError(k("En fazla {{max}} karakter."), REASON_MAX)),
})

export type PresentationsSettingValues = z.output<typeof presentationsSettingSchema>

/** Boş gerekçe gönderilmez (sunucu "kurum ayarı" yazar). */
export const toPresentationsSettingBody = ({ allowed, reason }: PresentationsSettingValues) =>
  reason ? { allowed, reason } : { allowed }

/** Yüklenebilir türler (docs/03): şablon .pptx / .potx, logo PNG / JPEG. Asıl denetim docgen-service'te. */
export const TEMPLATE_ACCEPT = ".pptx,.potx"
export const LOGO_ACCEPT = "image/png,image/jpeg"
const TEMPLATE_EXTENSIONS = [".pptx", ".potx"]

export const isTemplateFile = (file: File) => TEMPLATE_EXTENSIONS.some((ext) => file.name.toLowerCase().endsWith(ext))
export const isLogoFile = (file: File) => file.type === "image/png" || file.type === "image/jpeg"
