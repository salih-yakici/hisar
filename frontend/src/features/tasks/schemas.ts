import { z } from "zod"

import { taskInNotifyValues } from "@/lib/api-types.gen"
import { limitError } from "@/lib/form-errors"
import { k } from "@/lib/i18n"
import { toCron } from "./schedule"
import type { Preset } from "./schedule"

/** Görev sınırları (backend TaskIn ile aynı). */
const NAME_MIN = 2
const NAME_MAX = 80
const INSTRUCTIONS_MAX = 4000
const CRON_MAX = 100

const schedule = z
  .object({
    preset: z.custom<Preset>((v) => typeof v === "string"),
    time: z.string(),
    weekday: z.string(),
    everyHours: z.number(),
    cron: z.string().max(CRON_MAX, limitError(k("En fazla {{max}} karakter."), CRON_MAX)),
  })
  .refine((s) => !!toCron(s), { path: ["cron"], message: k("Cron ifadesini yaz.") })

/** Görev (OT O1–O2): ad, yayındaki asistan, talimat ve zamanlama zorunlu; cron'u sunucu doğrular. */
export const taskSchema = z.object({
  name: z
    .string()
    .trim()
    .min(NAME_MIN, limitError(k("En az {{min}} karakter."), NAME_MIN))
    .max(NAME_MAX, limitError(k("En fazla {{max}} karakter."), NAME_MAX)),
  assistant_id: z.string().min(1, k("Bir asistan seç.")),
  instructions: z
    .string()
    .trim()
    .min(1, k("Görevin işini yaz."))
    .max(INSTRUCTIONS_MAX, limitError(k("En fazla {{max}} karakter."), INSTRUCTIONS_MAX)),
  schedule,
  notify: z.enum(taskInNotifyValues),
  level: z.union([z.literal(0), z.literal(1), z.literal(2), z.literal(3), z.literal(4)]),
  email_result: z.boolean(),
})

export type TaskFormValues = z.input<typeof taskSchema>
