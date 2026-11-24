import { useId, useState } from "react"
import { zodResolver } from "@hookform/resolvers/zod"
import { ThumbsDownIcon, ThumbsUpIcon } from "lucide-react"
import { useForm } from "react-hook-form"
import { useTranslation } from "react-i18next"
import { z } from "zod"

import { InlineError } from "@/components/shared/inline-error"
import { Button } from "@/components/ui/button"
import { Textarea } from "@/components/ui/textarea"
import { feedbackInReasonAnyOf0Values } from "@/lib/api-types.gen"
import type { FeedbackInput, MessageFeedback } from "@/lib/chat/api"
import { enumMap, nonNullValues } from "@/lib/enum-map"
import { applyServerError, limitError } from "@/lib/form-errors"
import { k } from "@/lib/i18n"

const REASON_VALUES = nonNullValues(feedbackInReasonAnyOf0Values)
const REASON_LABELS = enumMap(feedbackInReasonAnyOf0Values)<string>({
  wrong: k("Yanlış bilgi"),
  incomplete: k("Eksik; dokümanlarda olmalıydı"),
  bad_source: k("Kaynak yanlış ya da ilgisiz"),
  irrelevant: k("Soruma cevap değil"),
  other: k("Diğer"),
})

/** Not sınırı (backend FeedbackIn ile aynı). */
const NOTE_MAX = 500

const feedbackSchema = z.object({
  reason: z.enum(REASON_VALUES),
  note: z
    .string()
    .trim()
    .max(NOTE_MAX, limitError(k("En fazla {{max}} karakter."), NOTE_MAX)),
  share: z.boolean(),
})

type FeedbackForm = z.input<typeof feedbackSchema>

/**
 * Cevaba geri bildirim (ADR-036). 👍 tek tıkla; 👎 neden + isteğe bağlı not + paylaşım. Paylaşılmazsa yöneticiye
 * yalnızca sayı gider; paylaşılırsa soru ve cevap kişisel veriler gizlenerek kurum yöneticisine değerlendirme adayı
 * olarak gider. Veri çekmez: kaydetme ve geri çekme çağırandan.
 */
export function AnswerFeedback({
  initial,
  canShare,
  onGive,
  onWithdraw,
}: {
  initial: MessageFeedback | null | undefined
  /** Paylaşım yalnızca asistan sohbetinde (değerlendirme seti olan yerde) */
  canShare: boolean
  onGive: (input: FeedbackInput) => Promise<MessageFeedback>
  onWithdraw: () => Promise<void>
}) {
  const { t } = useTranslation()
  const [given, setGiven] = useState<MessageFeedback | null>(initial ?? null)
  const [open, setOpen] = useState(false)
  const form = useForm<FeedbackForm>({
    resolver: zodResolver(feedbackSchema),
    defaultValues: { reason: "wrong", note: "", share: false },
  })
  const { errors, isSubmitting: busy } = form.formState
  const formId = useId()

  /** Bütün işlemler (beğen, geri çek, gönder) formun tek gönderim durumundan geçer: aynı anda bir istek. */
  const act = (fn: (v: FeedbackForm) => Promise<void>, fields: readonly (keyof FeedbackForm)[] = []) =>
    form.handleSubmit(async (v) => {
      try {
        await fn(v)
      } catch (error) {
        applyServerError(form, error, {}, fields)
      }
    })()

  const like = () =>
    act(async () => {
      if (given?.rating === 1) {
        await onWithdraw()
        setGiven(null)
      } else {
        setGiven(await onGive({ rating: 1, share: false }))
        setOpen(false)
      }
    })

  const dislike = () => {
    if (given?.rating === -1) return void act(async () => (await onWithdraw(), setGiven(null)))
    setOpen((v) => !v)
  }

  const submit = () =>
    act(
      async (v) => {
        setGiven(await onGive({ rating: -1, reason: v.reason, note: v.note || null, share: canShare && v.share }))
        setOpen(false)
      },
      ["reason", "note", "share"]
    )

  return (
    <div className="flex flex-col gap-2">
      <div className="flex flex-wrap items-center gap-1">
        <span className="mr-1 text-xs text-muted-foreground">
          {given
            ? given.shared
              ? t("Teşekkürler; yöneticiyle paylaşıldı.")
              : t("Teşekkürler.")
            : t("Bu cevap işine yaradı mı?")}
        </span>
        <Button
          variant="ghost"
          size="icon"
          className="size-7"
          aria-label={t("Beğendim")}
          aria-pressed={given?.rating === 1}
          disabled={busy}
          onClick={() => void like()}
        >
          <ThumbsUpIcon aria-hidden className={given?.rating === 1 ? "fill-current text-primary" : undefined} />
        </Button>
        <Button
          variant="ghost"
          size="icon"
          className="size-7"
          aria-label={t("Beğenmedim")}
          aria-pressed={given?.rating === -1}
          aria-expanded={open}
          aria-controls={formId}
          disabled={busy}
          onClick={dislike}
        >
          <ThumbsDownIcon aria-hidden className={given?.rating === -1 ? "fill-current text-destructive" : undefined} />
        </Button>
      </div>
      {open && (
        <form
          id={formId}
          className="flex flex-col gap-3 rounded-md border bg-muted/40 p-3"
          noValidate
          onSubmit={(e) => {
            e.preventDefault()
            void submit()
          }}
        >
          <fieldset className="flex flex-col gap-1.5">
            <legend className="mb-1 text-label font-medium">{t("Neyi beğenmedin?")}</legend>
            {REASON_VALUES.map((value) => (
              <label key={value} className="flex items-center gap-2 text-label">
                <input type="radio" value={value} className="size-4 accent-primary" {...form.register("reason")} />
                {t(REASON_LABELS[value])}
              </label>
            ))}
          </fieldset>
          <div className="flex flex-col gap-1">
            <label className="flex flex-col gap-1 text-label">
              {t("Not (isteğe bağlı)")}
              <Textarea
                rows={2}
                maxLength={500}
                placeholder={t("ör. doğru cevap 20 gün olmalıydı")}
                aria-invalid={!!errors.note}
                aria-describedby={errors.note ? `${formId}-note-error` : undefined}
                {...form.register("note")}
              />
            </label>
            {errors.note && (
              <span id={`${formId}-note-error`} className="text-xs text-destructive">
                {t(errors.note.message ?? "")}
              </span>
            )}
          </div>
          {canShare && (
            <label className="flex items-start gap-2 text-label">
              <input type="checkbox" className="mt-0.5 size-4 accent-primary" {...form.register("share")} />
              <span>
                {t("Soruyu ve cevabı kurum yöneticisiyle paylaş")}
                <span className="block text-xs text-muted-foreground">
                  {t(
                    "Asistanı iyileştirmek için kullanılır; kişisel veriler gizlenir. Paylaşmazsan yöneticiye yalnızca sayı gider."
                  )}
                </span>
              </span>
            </label>
          )}
          <div className="flex gap-2">
            <Button type="submit" size="sm" disabled={busy}>
              {busy ? t("Gönderiliyor…") : t("Gönder")}
            </Button>
            <Button type="button" size="sm" variant="ghost" onClick={() => setOpen(false)}>
              {t("Vazgeç")}
            </Button>
          </div>
        </form>
      )}
      <InlineError className="text-xs">{errors.root?.message}</InlineError>
    </div>
  )
}
