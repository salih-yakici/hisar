import { z } from "zod"

import { webhookInEventsValues } from "@/lib/api-types.gen"
import { limitError } from "@/lib/form-errors"
import { k } from "@/lib/i18n"

/** Adres sınırı (backend WebhookIn ile aynı). */
const URL_MAX = 500

/** Webhook ekle (ADR-048): adres ve en az bir olay; adresin genel olduğunu sunucu denetler. */
export const webhookSchema = z.object({
  url: z
    .string()
    .trim()
    .min(1, k("Adresi gir."))
    .max(URL_MAX, limitError(k("En fazla {{max}} karakter."), URL_MAX)),
  events: z.array(z.enum(webhookInEventsValues)).min(1, k("En az bir olay seç.")),
})

export type WebhookFormValues = z.input<typeof webhookSchema>
