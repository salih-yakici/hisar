import { z } from "zod"

import { messageLength } from "@/components/shared/chat/chat-composer"
import { limitError } from "@/lib/form-errors"
import { k } from "@/lib/i18n"
import { TENANT_LIMITS_DEFAULT, type TenantLimits } from "@/lib/tenant-limits/defaults"

/** Proje adı sınırı (backend `ProjectIn.name` ile aynı, sözleşme sabiti). */
export const PROJECT_NAME_MAX = 80

/** Kişisel proje formu (KPA): ad 1–80, talimat isteğe bağlı ve en çok kurumun `project_instructions_chars`'ı (sunucu
 * da uygular; sınır mesaja gömülmez, S11). Baş ve sondaki boşluk sayılmaz. */
export const projectSchemaFor = (limits: TenantLimits) =>
  z.object({
    name: z
      .string()
      .trim()
      .min(1, k("Projeye bir ad ver."))
      .max(PROJECT_NAME_MAX, limitError(k("Ad en çok {{max}} karakter olabilir."), PROJECT_NAME_MAX)),
    // Kod noktasıyla sayılır (sunucu ve sohbet yazma alanı gibi, `messageLength`): emoji bir karakter
    instructions: z
      .string()
      .trim()
      .refine(
        (v) => messageLength(v) <= limits.project_instructions_chars,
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
