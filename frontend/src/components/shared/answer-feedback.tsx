import { useId, useState } from "react"
import { ThumbsDownIcon, ThumbsUpIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { Button } from "@/components/ui/button"
import { Textarea } from "@/components/ui/textarea"
import type { FeedbackInput, MessageFeedback } from "@/lib/conversations"
import { errorMessage } from "@/lib/errors"
import { k } from "@/lib/i18n"

const REASONS = [
  { value: "wrong", label: k("Yanlış bilgi") },
  { value: "incomplete", label: k("Eksik; dokümanlarda olmalıydı") },
  { value: "bad_source", label: k("Kaynak yanlış ya da ilgisiz") },
  { value: "irrelevant", label: k("Soruma cevap değil") },
  { value: "other", label: k("Diğer") },
] as const

type Reason = (typeof REASONS)[number]["value"]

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
  const [reason, setReason] = useState<Reason>("wrong")
  const [note, setNote] = useState("")
  const [share, setShare] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<unknown>(null)
  const formId = useId()

  async function act(fn: () => Promise<void>) {
    setBusy(true)
    setError(null)
    try {
      await fn()
    } catch (e) {
      setError(e)
    } finally {
      setBusy(false)
    }
  }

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
    act(async () => {
      setGiven(await onGive({ rating: -1, reason, note: note.trim() || null, share: canShare && share }))
      setOpen(false)
    })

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
          onSubmit={(e) => {
            e.preventDefault()
            void submit()
          }}
        >
          <fieldset className="flex flex-col gap-1.5">
            <legend className="mb-1 text-[13px] font-medium">{t("Neyi beğenmedin?")}</legend>
            {REASONS.map((r) => (
              <label key={r.value} className="flex items-center gap-2 text-[13px]">
                <input
                  type="radio"
                  name={`${formId}-neden`}
                  value={r.value}
                  checked={reason === r.value}
                  onChange={() => setReason(r.value)}
                  className="size-4 accent-primary"
                />
                {t(r.label)}
              </label>
            ))}
          </fieldset>
          <label className="flex flex-col gap-1 text-[13px]">
            {t("Not (isteğe bağlı)")}
            <Textarea
              rows={2}
              maxLength={500}
              value={note}
              onChange={(e) => setNote(e.target.value)}
              placeholder={t("ör. doğru cevap 20 gün olmalıydı")}
            />
          </label>
          {canShare && (
            <label className="flex items-start gap-2 text-[13px]">
              <input
                type="checkbox"
                checked={share}
                onChange={(e) => setShare(e.target.checked)}
                className="mt-0.5 size-4 accent-primary"
              />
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
      {error != null && (
        <p role="alert" className="text-xs text-destructive">
          {errorMessage(error)}
        </p>
      )}
    </div>
  )
}
