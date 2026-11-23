/** Görev koşusunun sonucu (GK) Playground görünümüyle: solda cevap (sohbetin bileşeni: biçimli metin, özet kartları,
 * atıflar, dosyalar) ve onay kartı, yanda çalışma paneli (plan, canlı adımlar, kaynaklar). Koşu sürerken yenilenir. */
import { useTranslation } from "react-i18next"
import { AssistantAnswer } from "@/components/shared/chat/answer-parts"
import type { ChatActivity } from "@/components/shared/chat/conversation-types"
import { stepLabel } from "@/components/shared/chat/steps"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { WorkPanel } from "@/components/shared/playground/work-panel"
import { messageForCode } from "@/lib/errors"
import type { ChatFileRef, ChatPendingAction, ChatReply, ChatSourceRef, ChatStepRef } from "@/lib/chat/types"
import type { TaskApproval, TaskTranscript } from "../api"
import { useTaskApprovals, useTaskTranscript } from "../hooks"
import { ApprovalItem } from "./task-approvals"
import { isLive } from "../status"

const lastActive = (steps: ChatStepRef[]): ChatStepRef | undefined => {
  const last = steps[steps.length - 1]
  return last?.steps?.length ? (lastActive(last.steps) ?? last) : last
}

/** Çalışma panelinin "Onayını bekliyor" durumu için (kartın kendisi solda, görevin onay kartıyla). */
const pendingAction = (a: TaskApproval | undefined): ChatPendingAction => ({
  id: a?.action_id ?? "",
  connection: a?.connection ?? "",
  tool: a?.tool ?? "",
  arguments: a?.arguments ?? {},
  expires_at: a?.expires_at ?? "",
  four_eyes: a?.four_eyes ?? false,
})

/** Döküm → sohbetin cevap / etkinlik biçimi (Playground'un bileşenleri aynen kullanılır). */
export function toActivity(transcript: TaskTranscript, waiting: TaskApproval[]): ChatActivity {
  const { status } = transcript
  const steps = (transcript.steps ?? []) as unknown as ChatStepRef[]
  const pending = isLive(status)
  const reply: ChatReply | null =
    pending || status === "failed"
      ? null
      : {
          answer: transcript.answer ?? "",
          duration_ms: 0, // görev dökümünde süre yok; ölçü satırı atlar
          sources: (transcript.sources ?? []) as unknown as ChatSourceRef[],
          steps,
          files: (transcript.files ?? []) as unknown as ChatFileRef[],
          pending_action: status === "requires_action" ? pendingAction(waiting[0]) : null,
        }
  return { pending, failed: status === "failed", steps, reply }
}

export function TaskRunView({ taskId, runId }: { taskId: string; runId: string }) {
  const { t } = useTranslation()
  const transcript = useTaskTranscript(taskId, runId)
  const approvals = useTaskApprovals()
  if (transcript.isPending) return <LoadingSkeleton rows={2} />
  if (transcript.isError) return <ErrorState error={transcript.error} onRetry={() => transcript.refetch()} />
  const waiting = approvals.data?.filter((a) => a.run_id === runId) ?? []
  const activity = toActivity(transcript.data, waiting)
  const { status, error_code } = transcript.data
  const active = lastActive(activity.steps)
  const reply = activity.reply
  const worked = activity.steps.length > 0 || (reply?.sources.length ?? 0) > 0 || (reply?.files?.length ?? 0) > 0
  return (
    <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,22rem)] lg:items-start">
      <div className="flex min-w-0 flex-col gap-3">
        {activity.pending && (
          <p role="status" aria-live="polite" className="text-label text-muted-foreground">
            {status === "queued"
              ? t("Sırada bekliyor…")
              : active
                ? t("Çalışıyor: {{step}}", { step: stepLabel(active) })
                : t("Çalışıyor…")}
          </p>
        )}
        {activity.pending && (
          <div className="rounded-lg border border-dashed bg-card p-4 text-label text-muted-foreground">
            {t("Asistanın cevabı koşu bitince burada görünür; adımları yandan izleyebilirsin.")}
          </div>
        )}
        {waiting.length > 0 && (
          <ul className="flex flex-col gap-3" aria-label={t("Onayını bekleyenler")}>
            {waiting.map((a) => (
              <ApprovalItem key={a.action_id} approval={a} />
            ))}
          </ul>
        )}
        {reply?.answer && <AssistantAnswer result={reply} showMeta={false} detailsElsewhere />}
        {activity.failed && (
          <p className="text-sm text-destructive">
            {error_code ? messageForCode(error_code) : t("Koşu hatayla bitti.")}
          </p>
        )}
        {!activity.pending && !worked && (
          <p className="text-label text-muted-foreground">{t("Bu koşuda araç kullanılmadı.")}</p>
        )}
      </div>
      {(activity.pending || worked) && <WorkPanel activity={activity} />}
    </div>
  )
}
