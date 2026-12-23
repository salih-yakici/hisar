import { z } from "zod"

import { messageLength } from "@/components/shared/chat/chat-composer"
import { limitError } from "@/lib/form-errors"
import { k } from "@/lib/i18n"
import { TENANT_LIMITS_DEFAULT, type TenantLimits } from "@/lib/tenant-limits/defaults"

/** Proje adı sınırı (backend `ProjectIn.name` ile aynı, sözleşme sabiti). */
export const PROJECT_NAME_MAX = 80

/** Metin sınırı aşıyor mu: kayıtlı hâli değişmediyse sınır (sonradan düşse de) uygulanmaz, sunucudaki gibi; böylece
 * yalnızca ad değiştirilebilir. Kod noktasıyla sayılır (`messageLength`: sunucu ve yazma alanı gibi; emoji tek). */
export const exceeds = (text: string, max: number, saved?: string) => messageLength(text) > max && text.trim() !== saved

/** Kişisel proje formu (KPA): ad 1–80, talimat isteğe bağlı ve en çok kurumun `project_instructions_chars`'ı (sunucu
 * da uygular; sınır mesaja gömülmez, S11). Baş ve sondaki boşluk sayılmaz. `saved`: düzenlenen talimat. */
export const projectSchemaFor = (limits: TenantLimits, saved?: string) =>
  z.object({
    name: z
      .string()
      .trim()
      .min(1, k("Projeye bir ad ver."))
      .max(PROJECT_NAME_MAX, limitError(k("Ad en çok {{max}} karakter olabilir."), PROJECT_NAME_MAX)),
    instructions: z
      .string()
      .trim()
      .refine(
        (v) => !exceeds(v, limits.project_instructions_chars, saved),
        limitError(
          k("Talimat en çok {{max}} karakter olabilir. Kısaltıp yeniden kaydet."),
          limits.project_instructions_chars
        )
      ),
  })

export type ProjectFormInput = z.input<ReturnType<typeof projectSchemaFor>>
export type ProjectFormValues = z.output<ReturnType<typeof projectSchemaFor>>

/** Varsayılan sınırla şema (tip ve testler). */
export const projectSchema = projectSchemaFor(TENANT_LIMITS_DEFAULT)
