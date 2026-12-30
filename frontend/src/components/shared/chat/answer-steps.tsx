/** Cevabın adımları (KAY): canlı cevapta elde, kayıtlı sohbette tıklayınca gelir; ikisi aynı satırlarla. */
import { useId, useState } from "react"
import type { ReactNode } from "react"
import { useTranslation } from "react-i18next"

import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { StepRows } from "@/components/shared/step-rows"
import { Button } from "@/components/ui/button"
import { useMessageSteps } from "@/lib/chat/hooks"
import type { StoredStepsRef } from "@/lib/chat/api"
import type { ChatStepRef } from "@/lib/chat/types"
import { formatSeconds } from "@/lib/format"
import { chatStepView, joined } from "./step-view"
import type { DocumentNames } from "./step-labels"

function StepsToggle({ count, ms, children }: { count: number; ms?: number | null; children: () => ReactNode }) {
  const { t } = useTranslation()
  const [open, setOpen] = useState(false)
  const panel = useId()
  return (
    <div className="flex flex-col gap-1">
      <Button
        type="button"
        size="sm"
        variant="outline"
        className="min-h-11 w-fit tabular-nums sm:min-h-0"
        aria-expanded={open}
        aria-controls={open ? panel : undefined}
        onClick={() => setOpen(!open)}
      >
        {joined([t("{{count}} adım", { count }), !!ms && t("{{n}} sn", { n: formatSeconds(ms) })])}
      </Button>
      {open && (
        <div id={panel} className="border-y">
          {children()}
        </div>
      )}
    </div>
  )
}

export function AnswerSteps({ steps, ms, documents }: { steps: ChatStepRef[]; ms?: number; documents: DocumentNames }) {
  return (
    <StepsToggle count={steps.length} ms={ms}>
      {() => <ChatSteps steps={steps} documents={documents} />}
    </StepsToggle>
  )
}

export function StoredAnswerSteps({ stored, documents }: { stored: StoredStepsRef; documents: DocumentNames }) {
  return (
    <StepsToggle count={stored.count} ms={stored.ms}>
      {() => <StoredRows stored={stored} documents={documents} />}
    </StepsToggle>
  )
}

function StoredRows({ stored, documents }: { stored: StoredStepsRef; documents: DocumentNames }) {
  const { t } = useTranslation()
  const steps = useMessageSteps(stored)
  if (steps.isPending)
    return (
      <div className="py-2.5">
        <LoadingSkeleton rows={Math.min(stored.count, 3)} />
      </div>
    )
  if (steps.isError)
    return (
      <div className="py-2.5">
        <ErrorState error={steps.error} onRetry={() => void steps.refetch()} />
      </div>
    )
  return (
    <>
      <ChatSteps steps={steps.data} documents={documents} />
      <p className="border-t py-2 text-xs text-muted-foreground">
        {t("Yalnız sen görürsün. Konuşmayı silince adımlar da silinir.")}
      </p>
    </>
  )
}

function ChatSteps({ steps, documents }: { steps: ChatStepRef[]; documents: DocumentNames }) {
  const { t } = useTranslation()
  if (steps.length === 0)
    return <p className="py-2.5 text-label text-muted-foreground">{t("Gösterilecek adım yok.")}</p>
  return <StepRows label={t("Adımlar")} steps={steps.map((s) => chatStepView(s, documents))} />
}
