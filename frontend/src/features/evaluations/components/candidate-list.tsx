import { useState } from "react"
import { zodResolver } from "@hookform/resolvers/zod"
import { ThumbsDownIcon, ThumbsUpIcon } from "lucide-react"
import { useForm } from "react-hook-form"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import { FormField } from "@/components/shared/form-field"
import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { StatusBadge } from "@/components/shared/status-badge"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { Textarea } from "@/components/ui/textarea"
import { formatDateTime } from "@/lib/format"
import { applyServerError } from "@/lib/form-errors"
import { k } from "@/lib/i18n"
import { useAcceptCandidate, useDismissCandidate, useEvalCandidates } from "../hooks/use-evaluations"
import { candidateSchemaFor, termList, type CandidateFormValues } from "../schemas"
import type { EvalCandidate } from "../types"
import { InlineError } from "@/components/shared/inline-error"

/** Aday kartında cevap düz metin: kalın / italik işaretleri gösterilmez. */
const plain = (text: string) => text.replace(/\*\*(.+?)\*\*/g, "$1").replace(/(^|\s)\*(\S.*?)\*(?=\s|$)/g, "$1$2")

const REASONS: Record<string, string> = {
  wrong: k("Yanlış bilgi"),
  incomplete: k("Eksik; dokümanlarda olmalıydı"),
  bad_source: k("Kaynak yanlış ya da ilgisiz"),
  irrelevant: k("Soruma cevap değil"),
  other: k("Diğer"),
}

/**
 * Değerlendirme adayları (ADR-036): kullanıcıların açıkça paylaştığı, kişisel verileri gizlenmiş soru + cevaplar.
 * 👎 düzeltilmesi gereken davranış (yönetici doğru cevabı yazar), 👍 korunması gereken davranış. Sete eklenen soru
 * sonraki değerlendirmede ölçülür.
 */
export function CandidateList({
  assistantId,
  onAccepted,
  onRecord,
}: {
  assistantId: string
  onAccepted?: () => void
  /** DG: soruyu bağlı sistem senaryosu olarak kaydet (kayıt alanına götürür) */
  onRecord?: (question: string) => void
}) {
  const { t } = useTranslation()
  const candidates = useEvalCandidates(assistantId)
  const [editing, setEditing] = useState<EvalCandidate | null>(null)
  if (candidates.isPending) return <LoadingSkeleton rows={3} />
  if (candidates.isError) return <ErrorState error={candidates.error} onRetry={() => void candidates.refetch()} />
  if (candidates.data.length === 0)
    return (
      <EmptyState
        description={t(
          "Bekleyen aday yok. Kullanıcılar sohbette bir cevabı beğenmeyip yöneticiyle paylaşınca burada görünür."
        )}
      />
    )
  return (
    <div className="flex flex-col gap-3">
      <p className="text-label text-muted-foreground">
        {t("Kullanıcıların paylaştığı geri bildirimler; kişisel veriler gizlendi. Sete ekle ya da yoksay.")}
      </p>
      <ul className="flex flex-col gap-3">
        {candidates.data.map((c) => (
          <CandidateRow
            key={c.id}
            assistantId={assistantId}
            candidate={c}
            onAccept={() => setEditing(c)}
            onRecord={onRecord ? () => onRecord(c.question) : undefined}
          />
        ))}
      </ul>
      {editing && (
        <AcceptDialog
          assistantId={assistantId}
          candidate={editing}
          onClose={() => setEditing(null)}
          onAccepted={onAccepted}
        />
      )}
    </div>
  )
}

function CandidateRow({
  assistantId,
  candidate: c,
  onAccept,
  onRecord,
}: {
  assistantId: string
  candidate: EvalCandidate
  onAccept: () => void
  onRecord?: () => void
}) {
  const { t } = useTranslation()
  const dismiss = useDismissCandidate(assistantId)
  const negative = c.rating === -1
  return (
    <li className="flex flex-col gap-2 rounded-lg border bg-card p-4">
      <div className="flex flex-wrap items-center gap-2 text-label">
        {negative ? (
          <StatusBadge tone="danger">
            <ThumbsDownIcon aria-hidden className="mr-1 size-3" />
            {c.reason ? t(REASONS[c.reason] ?? c.reason) : t("Beğenilmedi")}
          </StatusBadge>
        ) : (
          <StatusBadge tone="success">
            <ThumbsUpIcon aria-hidden className="mr-1 size-3" />
            {t("Beğenildi")}
          </StatusBadge>
        )}
        {c.created_at && <span className="text-muted-foreground">{formatDateTime(c.created_at)}</span>}
      </div>
      <dl className="flex flex-col gap-2 text-sm">
        <div>
          <dt className="text-label text-muted-foreground">{t("Soru")}</dt>
          <dd className="break-words whitespace-pre-line">{c.question}</dd>
        </div>
        <div>
          <dt className="text-label text-muted-foreground">{t("Asistanın cevabı")}</dt>
          <dd className="line-clamp-4 break-words whitespace-pre-line">{plain(c.answer)}</dd>
        </div>
        {c.note && (
          <div>
            <dt className="text-label text-muted-foreground">{t("Kullanıcının notu")}</dt>
            <dd className="break-words">{c.note}</dd>
          </div>
        )}
      </dl>
      {dismiss.isError && <InlineError error={dismiss.error} />}
      <div className="flex gap-2">
        <Button size="sm" onClick={onAccept}>
          {t("Sete ekle")}
        </Button>
        {onRecord && (
          <Button size="sm" variant="outline" onClick={onRecord}>
            {t("Senaryo olarak kaydet")}
          </Button>
        )}
        <Button
          size="sm"
          variant="ghost"
          disabled={dismiss.isPending}
          onClick={() =>
            dismiss.mutate(
              { assistantId, candidateId: c.id },
              { onSuccess: () => toast.success(t("Aday yoksayıldı.")) }
            )
          }
        >
          {t("Yoksay")}
        </Button>
      </div>
    </li>
  )
}

function AcceptDialog({
  assistantId,
  candidate: c,
  onClose,
  onAccepted,
}: {
  assistantId: string
  candidate: EvalCandidate
  onClose: () => void
  onAccepted?: () => void
}) {
  const { t } = useTranslation()
  const accept = useAcceptCandidate(assistantId)
  const negative = c.rating === -1
  const form = useForm<CandidateFormValues>({
    resolver: zodResolver(candidateSchemaFor(negative)),
    defaultValues: { question: c.question, expected: negative ? "" : plain(c.answer), terms: "", tag: "geri-bildirim" },
  })
  const { errors } = form.formState
  const submit = form.handleSubmit((v) =>
    accept.mutate(
      {
        assistantId,
        candidateId: c.id,
        evalCase: {
          question: v.question,
          expected: v.expected,
          must_include: termList(v.terms),
          tag: v.tag || null,
          refuse: false,
        },
      },
      {
        onSuccess: () => {
          toast.success(t("Sete eklendi."))
          onAccepted?.()
          onClose()
        },
        onError: (error) =>
          applyServerError(form, error, { eval_case_duplicate: "question" }, ["question", "expected", "tag"]),
      }
    )
  )
  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent className="sm:max-w-xl">
        <form className="flex flex-col gap-4" onSubmit={(e) => void submit(e)} noValidate>
          <DialogHeader>
            <DialogTitle>{t("Değerlendirme setine ekle")}</DialogTitle>
            <DialogDescription>
              {negative
                ? t("Asistanın vermesi gereken doğru cevabı yaz; değerlendirme bu cevapla karşılaştırır.")
                : t("Beğenilen cevap beklenen cevap olarak dolduruldu; bu davranışın korunduğu ölçülür.")}
            </DialogDescription>
          </DialogHeader>
          <FormField id="candidate-question" label={t("Soru")} error={errors.question?.message}>
            {(aria) => (
              <Textarea id="candidate-question" rows={2} maxLength={2000} {...aria} {...form.register("question")} />
            )}
          </FormField>
          {negative && (
            <div className="flex flex-col gap-1 rounded-md bg-muted/50 p-3 text-label">
              <span className="text-muted-foreground">{t("Asistanın verdiği cevap")}</span>
              <span className="line-clamp-4 break-words whitespace-pre-line">{plain(c.answer)}</span>
            </div>
          )}
          <FormField id="candidate-expected" label={t("Beklenen cevap")} error={errors.expected?.message}>
            {(aria) => (
              <Textarea id="candidate-expected" rows={4} maxLength={4000} {...aria} {...form.register("expected")} />
            )}
          </FormField>
          <div className="grid gap-4 sm:grid-cols-2">
            <FormField id="candidate-terms" label={t("Geçmesi gereken ifadeler")} error={errors.terms?.message}>
              {(aria) => (
                <Input
                  id="candidate-terms"
                  placeholder={t("virgülle, ör. 20 gün, İK birimi")}
                  {...aria}
                  {...form.register("terms")}
                />
              )}
            </FormField>
            <FormField id="candidate-label" label={t("Etiket")} error={errors.tag?.message}>
              {(aria) => <Input id="candidate-label" maxLength={40} {...aria} {...form.register("tag")} />}
            </FormField>
          </div>
          {errors.root && <InlineError>{errors.root.message}</InlineError>}
          <DialogFooter>
            <Button type="button" variant="outline" onClick={onClose}>
              {t("Vazgeç")}
            </Button>
            <Button type="submit" disabled={accept.isPending}>
              {accept.isPending ? t("Ekleniyor…") : t("Sete ekle")}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}
