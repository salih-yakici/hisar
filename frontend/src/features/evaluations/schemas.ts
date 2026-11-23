import { z } from "zod"

import { limitError } from "@/lib/form-errors"
import { k } from "@/lib/i18n"

/** Değerlendirme sorusu sınırları (backend EvalCaseIn ile aynı). */
const QUESTION_MAX = 2000
const EXPECTED_MAX = 4000
const TERMS_MAX = 10
const TAG_MAX = 40

/** Virgülle ayrılmış "geçmesi gereken ifadeler" → liste. */
export const termList = (text: string) =>
  text
    .split(",")
    .map((x) => x.trim())
    .filter(Boolean)

/** Adayı sete ekle (ADR-036): beğenilmeyen cevapta doğru cevap zorunlu. */
export const candidateSchemaFor = (negative: boolean) =>
  z
    .object({
      question: z
        .string()
        .trim()
        .min(1, k("Soruyu yaz."))
        .max(QUESTION_MAX, limitError(k("En fazla {{max}} karakter."), QUESTION_MAX)),
      expected: z
        .string()
        .trim()
        .max(EXPECTED_MAX, limitError(k("En fazla {{max}} karakter."), EXPECTED_MAX)),
      terms: z
        .string()
        .refine((v) => termList(v).length <= TERMS_MAX, limitError(k("En fazla {{max}} ifade."), TERMS_MAX)),
      tag: z
        .string()
        .trim()
        .max(TAG_MAX, limitError(k("En fazla {{max}} karakter."), TAG_MAX)),
    })
    .superRefine((v, ctx) => {
      if (negative && !v.expected)
        ctx.addIssue({ code: "custom", path: ["expected"], message: k("Beğenilmeyen cevap için doğru cevabı yaz.") })
    })

export type CandidateFormValues = z.input<ReturnType<typeof candidateSchemaFor>>
