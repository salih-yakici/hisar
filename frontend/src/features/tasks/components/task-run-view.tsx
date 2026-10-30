/** Görev koşusunun dökümü (GK): plan, adımlar (iç içe alt görevler), onay kartı, cevap. Koşu sürerken yenilenir. */
import { useTranslation } from "react-i18next"
import { PlanCard, StepItems, latestPlan, stepLabel } from "@/components/shared/chat/steps"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import type { ChatStepRef } from "@/lib/chat/types"
import { useTaskApprovals, useTaskTranscript } from "../hooks"
import { ApprovalItem } from "./task-approvals"

const lastActive = (steps: ChatStepRef[]): ChatStepRef | undefined => {
  const last = steps[steps.length - 1]
  return last?.steps?.length ? (lastActive(last.steps) ?? last) : last
}

export function TaskRunView({ taskId, runId }: { taskId: string; runId: string }) {
  const { t } = useTranslation()
  const transcript = useTaskTranscript(taskId, runId)
  const approvals = useTaskApprovals()
  if (transcript.isPending) return <LoadingSkeleton rows={2} />
  if (transcript.isError) return <ErrorState error={transcript.error} onRetry={() => transcript.refetch()} />
  const { status, answer } = transcript.data
  const steps = (transcript.data.steps ?? []) as unknown as ChatStepRef[]
  const live = status === "queued" || status === "running"
  const plan = latestPlan(steps)
  const active = lastActive(steps)
  const waiting = approvals.data?.filter((a) => a.run_id === runId) ?? []
  return (
    <div className="flex flex-col gap-3 rounded-lg border bg-muted/20 p-3">
      {live && (
        <p role="status" aria-live="polite" className="text-[13px] text-muted-foreground">
          {status === "queued"
            ? t("Sırada bekliyor…")
            : active
              ? t("Çalışıyor: {{step}}", { step: stepLabel(active) })
              : t("Çalışıyor…")}
        </p>
      )}
      {plan && plan.length > 0 && <PlanCard items={plan} live={live} />}
      {steps.length > 0 ? (
        <div className="text-[13px] text-muted-foreground">
          <StepItems steps={steps} />
        </div>
      ) : (
        !live && <p className="text-[13px] text-muted-foreground">{t("Bu koşuda araç kullanılmadı.")}</p>
      )}
      {waiting.length > 0 && (
        <ul className="flex flex-col gap-3" aria-label={t("Onayını bekleyenler")}>
          {waiting.map((a) => (
            <ApprovalItem key={a.action_id} approval={a} />
          ))}
        </ul>
      )}
      {answer && !live && <p className="text-sm break-words whitespace-pre-line">{answer}</p>}
    </div>
  )
}
