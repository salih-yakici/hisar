/** Görev onay kutusu (OT O2): kendi görevlerinin onay bekleyen yazma işlemleri (kademe 2). Karar yalnızca sahibin;
 * koşu arka planda kaldığı yerden sürer. Bekleyen yoksa bölüm hiç görünmez. */
import { useState } from "react"
import { Link } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"
import { ActionApproval } from "@/components/shared/chat/action-approval"
import { StatusBadge } from "@/components/shared/status-badge"
import { ApiError } from "@/lib/api-error"
import { errorMessage } from "@/lib/errors"
import { formatDateTime } from "@/lib/format"
import type { TaskApproval, TaskDecision } from "../api"
import { useDecideTaskAction, useTaskApprovals } from "../hooks"

export function TaskApprovals() {
  const { t } = useTranslation()
  const approvals = useTaskApprovals()
  if (!approvals.data?.length) return null
  return (
    <section aria-labelledby="task-approvals" className="flex flex-col gap-3">
      <h2 id="task-approvals" className="flex items-center gap-2 text-base font-semibold">
        {t("Onayını bekleyenler")}
        <StatusBadge tone="warning">{approvals.data.length}</StatusBadge>
      </h2>
      <p className="text-sm text-muted-foreground">
        {t("Görevlerin bu işlemleri yapmak için senin onayını bekliyor. Onaylamazsan hiçbir şey yazılmaz.")}
      </p>
      <ul className="flex flex-col gap-3" aria-label={t("Onayını bekleyenler")}>
        {approvals.data.map((a) => (
          <ApprovalItem key={`${a.run_id}:${a.action_id}`} approval={a} />
        ))}
      </ul>
    </section>
  )
}

/** Karar bu arada başka yerden verilmiş ya da koşu ilerlemiş (KDT). `four_eyes_waiting` ve `mcp_action_expired` bu
 * demek değildir; kendi iletileri kalır. */
const LATE_DECISION = ["run_not_waiting", "mcp_action_decided", "mcp_action_not_found"]

export function ApprovalItem({ approval: a }: { approval: TaskApproval }) {
  const { t } = useTranslation()
  const decide = useDecideTaskAction()
  const [decided, setDecided] = useState<"deciding-approve" | "deciding-reject">()
  const onDecide = async (
    decision: TaskDecision["decision"],
    extra?: { args?: Record<string, unknown>; message?: string }
  ) => {
    const approved = decision === "approve" || decision === "edit"
    setDecided(approved ? "deciding-approve" : "deciding-reject")
    try {
      await decide.mutateAsync({ approval: a, decision: { decision, ...extra } })
    } catch (e) {
      setDecided(undefined)
      const late = e instanceof ApiError && LATE_DECISION.includes(e.code)
      toast.error(late ? t("Bu işlem için karar zaten verilmiş; sonucu koşuda gör.") : errorMessage(e))
      return
    }
    toast.success(
      approved
        ? t("Onaylandı; görev sürüyor.")
        : decision === "respond"
          ? t("Not asistana iletildi; işlem yapılmadı.")
          : t("Vazgeçildi; hiçbir şey yazılmadı.")
    )
  }
  return (
    <li className="flex flex-col gap-1.5">
      <span className="text-xs text-muted-foreground">
        {t("{{name}} · {{date}}", { name: a.task_name, date: formatDateTime(a.since) })}{" "}
        <Link
          to="/tasks/$taskId"
          params={{ taskId: a.task_id }}
          search={{ run: a.run_id }}
          className="underline-offset-4 hover:underline"
        >
          {t("Koşuyu aç")}
        </Link>
      </span>
      <ActionApproval
        action={{
          id: a.action_id,
          connection: a.connection,
          tool: a.tool,
          arguments: a.arguments,
          expires_at: a.expires_at ?? a.since,
          four_eyes: a.four_eyes,
          outcome_unknown_before: a.outcome_unknown_before,
        }}
        autoResume
        decided={decided}
        disabled={decide.isPending}
        onDecide={(d, extra) => void onDecide(d, extra)}
      />
    </li>
  )
}
