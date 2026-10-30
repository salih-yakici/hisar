import { useState } from "react"
import { ThumbsDownIcon, ThumbsUpIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"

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
import { Label } from "@/components/ui/label"
import { Textarea } from "@/components/ui/textarea"
import { errorMessage } from "@/lib/errors"
import { formatDateTime } from "@/lib/format"
import { k } from "@/lib/i18n"
import { useAcceptCandidate, useDismissCandidate, useEvalCandidates } from "../hooks/use-evaluations"
import type { EvalCandidate } from "../types"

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
      <p className="text-[13px] text-muted-foreground">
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
      <div className="flex flex-wrap items-center gap-2 text-[13px]">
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
          <dt className="text-[13px] text-muted-foreground">{t("Soru")}</dt>
          <dd className="break-words whitespace-pre-line">{c.question}</dd>
        </div>
        <div>
          <dt className="text-[13px] text-muted-foreground">{t("Asistanın cevabı")}</dt>
          <dd className="line-clamp-4 break-words whitespace-pre-line">{plain(c.answer)}</dd>
        </div>
        {c.note && (
          <div>
            <dt className="text-[13px] text-muted-foreground">{t("Kullanıcının notu")}</dt>
            <dd className="break-words">{c.note}</dd>
          </div>
        )}
      </dl>
      {dismiss.isError && (
        <p role="alert" className="text-sm text-destructive">
          {errorMessage(dismiss.error)}
        </p>
      )}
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
  const [question, setQuestion] = useState(c.question)
  const [expected, setExpected] = useState(negative ? "" : plain(c.answer))
  const [terms, setTerms] = useState("")
  const [tag, setTag] = useState("geri-bildirim")
  const [touched, setTouched] = useState(false)
  const missingQuestion = !question.trim()
  const missingExpected = negative && !expected.trim()
  const submit = () => {
    setTouched(true)
    if (missingQuestion || missingExpected) return
    accept.mutate(
      {
        assistantId,
        candidateId: c.id,
        evalCase: {
          question: question.trim(),
          expected: expected.trim(),
          must_include: terms
            .split(",")
            .map((x) => x.trim())
            .filter(Boolean),
          tag: tag.trim() || null,
          refuse: false,
        },
      },
      {
        onSuccess: () => {
          toast.success(t("Sete eklendi."))
          onAccepted?.()
          onClose()
        },
      }
    )
  }
  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent className="sm:max-w-xl">
        <form
          className="flex flex-col gap-4"
          onSubmit={(e) => {
            e.preventDefault()
            submit()
          }}
        >
          <DialogHeader>
            <DialogTitle>{t("Değerlendirme setine ekle")}</DialogTitle>
            <DialogDescription>
              {negative
                ? t("Asistanın vermesi gereken doğru cevabı yaz; değerlendirme bu cevapla karşılaştırır.")
                : t("Beğenilen cevap beklenen cevap olarak dolduruldu; bu davranışın korunduğu ölçülür.")}
            </DialogDescription>
          </DialogHeader>
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="candidate-question">{t("Soru")}</Label>
            <Textarea
              id="candidate-question"
              rows={2}
              maxLength={2000}
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              aria-invalid={touched && missingQuestion}
            />
          </div>
          {negative && (
            <div className="flex flex-col gap-1 rounded-md bg-muted/50 p-3 text-[13px]">
              <span className="text-muted-foreground">{t("Asistanın verdiği cevap")}</span>
              <span className="line-clamp-4 break-words whitespace-pre-line">{plain(c.answer)}</span>
            </div>
          )}
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="candidate-expected">{t("Beklenen cevap")}</Label>
            <Textarea
              id="candidate-expected"
              rows={4}
              maxLength={4000}
              value={expected}
              onChange={(e) => setExpected(e.target.value)}
              aria-invalid={touched && missingExpected}
            />
            {touched && missingExpected && (
              <p className="text-xs text-destructive">{t("Beğenilmeyen cevap için doğru cevabı yaz.")}</p>
            )}
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="candidate-terms">{t("Geçmesi gereken ifadeler")}</Label>
              <Input
                id="candidate-terms"
                value={terms}
                onChange={(e) => setTerms(e.target.value)}
                placeholder={t("virgülle, ör. 20 gün, İK birimi")}
              />
            </div>
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="candidate-label">{t("Etiket")}</Label>
              <Input id="candidate-label" maxLength={40} value={tag} onChange={(e) => setTag(e.target.value)} />
            </div>
          </div>
          {accept.isError && (
            <p role="alert" className="text-sm text-destructive">
              {errorMessage(accept.error)}
            </p>
          )}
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
